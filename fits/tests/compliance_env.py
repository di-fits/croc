# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0

"""OBI compliance test environments.

Two environments are provided — choose the one appropriate for the DUT:

ObiProtocolEnv
  Agent + protocol checker only.  Works for any OBI subordinate regardless of
  what the DUT does with the data (memory, registers, counters, …).
  The ObiProtocolChecker runs cycle-accurately in the background and raises
  UVMError immediately on any R-2–R-10, R-21.3, or R-22 violation.

ObiMemComplianceEnv  (extends ObiProtocolEnv)
  Adds a write/read reference-model scoreboard (ObiScoreboard).  Use only for
  SRAM-like DUTs where rdata is expected to echo the last written value at the
  same address.  For register-mapped peripherals (CLINT, GPIO, …) this
  scoreboard will produce false failures and must not be used.

ObiComplianceEnv
  Backward-compatible alias for ObiMemComplianceEnv.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pyuvm import uvm_env

from vip.obi_agent            import ObiAgent
from vip.obi_scoreboard       import ObiScoreboard
from vip.obi_protocol_checker import ObiProtocolChecker


class ObiProtocolEnv(uvm_env):
    """Protocol-only environment: agent + cycle-accurate OBI checker.

    Suitable for any OBI subordinate.  The monitor's analysis port is not
    connected to any scoreboard; functional correctness checking is left to the
    individual test bodies.
    """

    def build_phase(self):
        self.agent   = ObiAgent("agent", self)
        self.checker = ObiProtocolChecker("checker", self)

    def connect_phase(self):
        pass  # no scoreboard — monitor ap intentionally unconnected


class ObiMemComplianceEnv(ObiProtocolEnv):
    """Protocol environment extended with a memory-model scoreboard.

    In addition to all checks in ObiProtocolEnv, this environment maintains a
    word-addressed reference memory and verifies that each read response returns
    the value last written to that address.

    Use only for SRAM-like DUTs (memory-echo semantics required).
    """

    def build_phase(self):
        super().build_phase()
        self.scoreboard = ObiScoreboard("scoreboard", self)

    def connect_phase(self):
        self.agent.monitor.ap.connect(self.scoreboard.analysis_export)


# Backward-compatible alias — existing code that imports ObiComplianceEnv
# continues to work and gets the full memory-model checking environment.
ObiComplianceEnv = ObiMemComplianceEnv
