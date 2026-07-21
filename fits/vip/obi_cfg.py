# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0
#
"""OBI configuration loader and feature-model evaluator.

Loads a DUT config (fits/duts/<name>/config.yaml) and validates it against
the canonical feature model (fits/spec/obi_features.yaml).

Public API
----------
ObiCfg            — dataclass: all OBI parameters + DUT capabilities
ObiCfg.from_file  — load + validate from a config.yaml path
ObiCfg.applies    — evaluate a feature-model condition string
ObiCfg.active_tests — ordered test list for this configuration
ObiCfg.coverage_table — coverage matrix (covered / N/A / gap)
load_features     — load raw feature model YAML
cfg_from_env      — load ObiCfg from OBI_DUT_CONFIG env var (or default)

CLI (used by Makefile)
----------------------
  python3 vip/obi_cfg.py --config duts/sram/config.yaml --list-tests
  python3 vip/obi_cfg.py --config duts/clint/config.yaml --coverage
"""

import os
import sys
import argparse
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Union

# PyYAML — listed in requirements.txt
try:
    import yaml
except ImportError:
    sys.exit(
        "ERROR: PyYAML not installed. Run: pip install -r fits/requirements.txt"
    )

# Canonical path to the feature model, relative to this file.
_FITS_ROOT    = Path(__file__).parent.parent
FEATURES_PATH = _FITS_ROOT / "spec" / "obi_features.yaml"


# ---------------------------------------------------------------------------
# ObiCfg dataclass
# ---------------------------------------------------------------------------

@dataclass
class ObiCfg:
    """Complete OBI configuration instance for one DUT.

    All fields have defaults matching the most common 'minimal' OBI config
    so that ObiCfg() is a safe stand-alone default for tests that do not
    set OBI_DUT_CONFIG.
    """

    # --- OBI parameters (from obi_features.yaml §parameters) ---------------
    UseRReady:  bool = False
    CombGnt:    bool = False
    DataWidth:  int  = 32
    AddrWidth:  int  = 32
    IdWidth:    int  = 1
    BeFull:     bool = True
    Integrity:  bool = False
    HasAExt:    bool = False
    AuserWidth: int  = 0
    WuserWidth: int  = 0
    RuserWidth: int  = 0
    MidWidth:   int  = 0
    AchkWidth:  int  = 0
    RchkWidth:  int  = 0

    # --- DUT capabilities (from config.yaml §capabilities) -----------------
    is_memory:  bool = False   # rdata echoes written value → scoreboard / functional tests
    multi_link: bool = False   # DUT exposes multiple OBI links (R-24, R-25)

    # --- Metadata (from config.yaml top-level) ------------------------------
    dut_name:    str = ""
    description: str = ""

    # --- Non-OBI port initializations (from config.yaml §extra_port_init) --
    # Maps port name → integer value to drive before reset in base_test.py.
    extra_port_init: Dict[str, int] = field(default_factory=dict)

    # -----------------------------------------------------------------------
    # Expression evaluation
    # -----------------------------------------------------------------------

    def _ctx(self) -> Dict[str, Any]:
        """Return the evaluation namespace for applies_when / present_when
        expressions in the feature model."""
        return {
            # OBI parameters
            "UseRReady":  self.UseRReady,
            "CombGnt":    self.CombGnt,
            "DataWidth":  self.DataWidth,
            "AddrWidth":  self.AddrWidth,
            "IdWidth":    self.IdWidth,
            "BeFull":     self.BeFull,
            "Integrity":  self.Integrity,
            "HasAExt":    self.HasAExt,
            "AuserWidth": self.AuserWidth,
            "WuserWidth": self.WuserWidth,
            "RuserWidth": self.RuserWidth,
            "MidWidth":   self.MidWidth,
            "AchkWidth":  self.AchkWidth,
            "RchkWidth":  self.RchkWidth,
            # Capabilities (usable in requires_capability expressions)
            "MultiLink":  self.multi_link,
            "is_memory":  self.is_memory,
            # Built-in sentinel — "applies_when: always" evaluates to True
            "always":     True,
        }

    def applies(self, condition: Union[str, bool, None]) -> bool:
        """Return True iff *condition* holds for this configuration.

        Accepts:
          True / "always"   → always True
          False             → always False
          Python expression → evaluated against OBI parameter context
        """
        if condition is None or condition is True or condition == "always":
            return True
        if condition is False:
            return False
        try:
            return bool(eval(str(condition), {"__builtins__": {}}, self._ctx()))
        except Exception as exc:
            raise ValueError(
                f"Cannot evaluate feature-model condition {condition!r}: {exc}"
            ) from exc

    # -----------------------------------------------------------------------
    # Test discovery
    # -----------------------------------------------------------------------

    def active_tests(self, features: dict) -> List[str]:
        """Return the ordered, deduplicated list of test module suffixes
        (e.g. 'reset', 'handshake') that should run for this configuration.

        Inclusion rules:
          1. The parent requirement's applies_when must hold.
          2. If a test entry specifies requires_capability, that capability
             attribute must be True on this ObiCfg instance.

        The top-level 'functional' section is appended last; its tests are
        only included when is_memory=True.
        """
        seen:  set  = set()
        tests: list = []

        def _add(name: str) -> None:
            if name not in seen:
                seen.add(name)
                tests.append(name)

        for req in features.get("requirements", {}).values():
            if not self.applies(req.get("applies_when", "always")):
                continue
            for entry in req.get("tests", []):
                if isinstance(entry, dict):
                    cap = entry.get("requires_capability")
                    if cap and not getattr(self, cap, False):
                        continue
                    _add(entry["name"])
                else:
                    _add(str(entry))

        # Functional tests — memory-echo semantics required
        func = features.get("functional", {})
        if self.is_memory:
            for t in func.get("tests", []):
                _add(str(t))

        return tests

    # -----------------------------------------------------------------------
    # Coverage report
    # -----------------------------------------------------------------------

    def coverage_table(self, features: dict) -> List[Dict[str, str]]:
        """Return a list of row dicts for all requirements in the feature model.

        Each row has keys: req, status, description, condition.

        Status values:
          covered          — checker: true or tests list is non-empty
          gap              — requirement applies but no checker or tests
          driver/structural — note field present; non-dynamically-testable
          N/A              — applies_when condition is False for this config
        """
        rows = []
        for req_id, req in features.get("requirements", {}).items():
            cond = req.get("applies_when", "always")
            if not self.applies(cond):
                status = "N/A"
            elif req.get("note"):
                status = "driver/structural"
            elif req.get("checker") or req.get("tests"):
                status = "covered"
            else:
                status = "gap"
            rows.append({
                "req":         req_id,
                "status":      status,
                "description": req.get("description", ""),
                "condition":   str(cond),
            })
        return rows

    # -----------------------------------------------------------------------
    # Constraint validation
    # -----------------------------------------------------------------------

    def validate(self, features: dict) -> None:
        """Raise ValueError if any feature model constraint is violated."""
        for constraint in features.get("constraints", []):
            if_expr  = constraint["if"]
            req_expr = constraint["requires"]
            reason   = constraint.get("reason", "")
            if self.applies(if_expr) and not self.applies(req_expr):
                raise ValueError(
                    f"OBI config constraint violated: "
                    f"'{if_expr}' requires '{req_expr}'. {reason}"
                )

    # -----------------------------------------------------------------------
    # Factory
    # -----------------------------------------------------------------------

    @classmethod
    def from_file(
        cls,
        config_path:   Union[str, Path],
        features_path: Union[str, Path, None] = None,
    ) -> "ObiCfg":
        """Load an ObiCfg from a DUT config.yaml and validate it.

        Args:
            config_path:   path to fits/duts/<name>/config.yaml
            features_path: path to obi_features.yaml
                           (default: fits/spec/obi_features.yaml)

        Raises:
            FileNotFoundError  — if either YAML file does not exist
            ValueError         — if a feature-model constraint is violated
        """
        config_path   = Path(config_path)
        features_path = Path(features_path) if features_path else FEATURES_PATH

        with open(config_path) as fh:
            raw = yaml.safe_load(fh)
        with open(features_path) as fh:
            features = yaml.safe_load(fh)

        obi  = raw.get("obi",          {}) or {}
        caps = raw.get("capabilities", {}) or {}
        epi  = raw.get("extra_port_init", {}) or {}

        cfg = cls(
            UseRReady  = bool(obi.get("UseRReady",  False)),
            CombGnt    = bool(obi.get("CombGnt",    False)),
            DataWidth  = int(obi.get("DataWidth",   32)),
            AddrWidth  = int(obi.get("AddrWidth",   32)),
            IdWidth    = int(obi.get("IdWidth",     1)),
            BeFull     = bool(obi.get("BeFull",     True)),
            Integrity  = bool(obi.get("Integrity",  False)),
            HasAExt    = bool(obi.get("HasAExt",    False)),
            AuserWidth = int(obi.get("AuserWidth",  0)),
            WuserWidth = int(obi.get("WuserWidth",  0)),
            RuserWidth = int(obi.get("RuserWidth",  0)),
            MidWidth   = int(obi.get("MidWidth",    0)),
            AchkWidth  = int(obi.get("AchkWidth",   0)),
            RchkWidth  = int(obi.get("RchkWidth",   0)),
            is_memory  = bool(caps.get("is_memory",  False)),
            multi_link = bool(caps.get("multi_link", False)),
            dut_name   = str(raw.get("dut",         "")),
            description= str(raw.get("description", "")),
            extra_port_init = {str(k): int(v) for k, v in epi.items()},
        )

        cfg.validate(features)
        return cfg


# ---------------------------------------------------------------------------
# Module-level helpers
# ---------------------------------------------------------------------------

def load_features(features_path: Union[str, Path, None] = None) -> dict:
    """Load and return the raw feature model YAML as a dict."""
    path = Path(features_path) if features_path else FEATURES_PATH
    with open(path) as fh:
        return yaml.safe_load(fh)


def cfg_from_env() -> ObiCfg:
    """Load ObiCfg from the OBI_DUT_CONFIG environment variable.

    Returns ObiCfg() (safe defaults) if the variable is not set, so VIP
    components work even when OBI_DUT_CONFIG is absent.
    """
    path = os.environ.get("OBI_DUT_CONFIG", "").strip()
    if path:
        return ObiCfg.from_file(path)
    return ObiCfg()


# ---------------------------------------------------------------------------
# CLI — invoked by Makefile to derive ALL_TESTS and show coverage tables
# ---------------------------------------------------------------------------

def _cli() -> None:
    parser = argparse.ArgumentParser(
        description="OBI feature-model evaluator — derives test lists and coverage tables",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python3 vip/obi_cfg.py --config duts/sram/config.yaml --list-tests\n"
            "  python3 vip/obi_cfg.py --config duts/clint/config.yaml --coverage\n"
        ),
    )
    parser.add_argument(
        "--config", "-c",
        required=True,
        metavar="CONFIG_YAML",
        help="Path to the DUT config.yaml (fits/duts/<name>/config.yaml)",
    )
    parser.add_argument(
        "--features", "-f",
        default=str(FEATURES_PATH),
        metavar="FEATURES_YAML",
        help=f"Path to obi_features.yaml (default: {FEATURES_PATH})",
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--list-tests",
        action="store_true",
        help="Print space-separated test module suffixes for this config (Makefile use)",
    )
    mode.add_argument(
        "--coverage",
        action="store_true",
        help="Print human-readable coverage table for this config",
    )
    args = parser.parse_args()

    cfg      = ObiCfg.from_file(args.config, args.features)
    features = load_features(args.features)

    if args.list_tests:
        print(" ".join(cfg.active_tests(features)))
        return

    # --coverage output
    table  = cfg.coverage_table(features)
    w_req  = max(len(r["req"])    for r in table)
    w_stat = max(len(r["status"]) for r in table)
    sep    = "=" * (w_req + w_stat + 52)

    print(f"\nOBI Conformance Coverage")
    print(f"  DUT:    {cfg.dut_name}  ({cfg.description})")
    print(f"  Config: UseRReady={cfg.UseRReady}  CombGnt={cfg.CombGnt}  "
          f"BeFull={cfg.BeFull}  IdWidth={cfg.IdWidth}  "
          f"Integrity={cfg.Integrity}  HasAExt={cfg.HasAExt}")
    print(sep)
    print(f"  {'Req':<{w_req}}  {'Status':<{w_stat}}  Description")
    print(sep.replace("=", "-"))
    for row in table:
        print(f"  {row['req']:<{w_req}}  {row['status']:<{w_stat}}  {row['description']}")
    print(sep.replace("=", "-"))

    counts: Dict[str, int] = {}
    for row in table:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    summary = "  " + "  ".join(f"{k}: {v}" for k, v in sorted(counts.items()))
    print(summary)
    print()


if __name__ == "__main__":
    _cli()
