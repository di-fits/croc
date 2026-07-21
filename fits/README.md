# FITS OBI Conformance Suite

A config-driven [OBI v1.6.0](spec/OBI.md) conformance test suite built on
[cocotb](https://www.cocotb.org/) + [pyuvm](https://github.com/pyuvm/pyuvm).
A single, reusable OBI VIP (agent, driver, monitor, passive protocol checker)
is run against per-IP DUT wrappers under `duts/`. Which requirement tests apply
to a given DUT is derived automatically from a declarative feature model
(`spec/obi_features.yaml`) evaluated against that DUT's `config.yaml` — there
is no manually maintained test list.

## Setup

```sh
pip install -r requirements.txt   # cocotb>=1.9, pyuvm>=2.9, PyYAML>=6.0
# or: make deps
```

A simulator is required: [Verilator](https://www.veripool.org/verilator/)
(default) or [Icarus Verilog](http://iverilog.icarus.com/) (`SIM=icarus`).
RTL sources are pulled from `../rtl` (the croc repo) via each DUT's
`Makefile.dut`.

> **`SIM=icarus` is currently broken for every DUT.** Both `fits/if/obi_pkg.sv`
> and the upstream `rtl/obi/obi_pkg.sv` define `obi_optional_cfg_t` constants
> using named SystemVerilog assignment patterns (`'{UseAtop: 1'b0, ...}`).
> Icarus Verilog does not support the named-field form of `'{...}` patterns
> for packed structs — only positional (`'{1'b0, ...}`) — and fails with a
> `syntax error` at the first such localparam. Use the default `SIM=verilator`
> until this is addressed upstream.

## Running

```sh
make                        # SRAM suite (default DUT)
make DUT=sram               # same, explicit
make DUT=clint               # CLINT OBI protocol suite
make DUT=sram TEST=reset     # single test (test_reset or reset both work)
make DUT=clint SIM=icarus    # Icarus instead of Verilator — currently broken, see Setup note below
make DUT=sram WAVES=1        # FST waveform dump (Verilator only)
make list-duts                # list available DUTs
make clean-all                # remove build artifacts for the current DUT
make clean-all-duts           # remove build artifacts for all DUTs
```

Each DUT gets isolated build artifacts: `sim_build_<dut>/` and
`results_<dut>.xml`, so `sram` and `clint` runs never clobber each other.

## Interpreting results

cocotb prints a summary table at the end of the run:

```
** TEST                          STATUS  SIM TIME (ns)  REAL TIME (s)  RATIO (ns/s) **
** tests.test_reset.test_reset    PASS         100.00           0.00     162381.11  **
** TESTS=1 PASS=1 FAIL=0 SKIP=0                100.00           0.00     108717.06  **
```

- `make` exits non-zero if any test `FAIL`s — check this in CI rather than
  parsing the table.
- A machine-readable JUnit report is written to `results_<dut>.xml`.
- The passive `ObiProtocolChecker` (`vip/obi_protocol_checker.py`) runs
  continuously during **every** test and fails the simulation immediately on
  any protocol violation (unstable handshake signals, response-per-transfer
  mismatch, etc.), gated by the DUT's config (e.g. `R-7`/`R-7.1` only checked
  when `BeFull=false`). A `PASS` therefore means both the test's specific
  functional intent *and* the continuous protocol assertions held for its
  whole duration.
- Test modules are named after what they exercise
  (`tests/test_<name>.py`); each documents in its docstring/comments which OBI
  requirement IDs (`R-2`, `R-8.1`, `R-22`, …) it covers. Requirement IDs map
  1:1 to sections in [`spec/OBI.md`](spec/OBI.md).

## Coverage — which requirements apply to a DUT

```sh
python3 vip/obi_cfg.py --config duts/sram/config.yaml --coverage
python3 vip/obi_cfg.py --config duts/clint/config.yaml --coverage
```

Prints a per-requirement table with one of four statuses:

| Status              | Meaning                                                            |
|----------------------|---------------------------------------------------------------------|
| `covered`             | Checked by the passive checker and/or exercised by a `tests/test_*` module |
| `gap`                 | Requirement applies to this config but has no checker or test yet   |
| `N/A`                  | Requirement's `applies_when` condition is false for this config (e.g. `R-7` when `BeFull=true`) |
| `driver/structural`   | Not dynamically testable in simulation (e.g. tie-off rules); documented as a design constraint instead |

`--list-tests` prints the same derivation as a space-separated list of test
module suffixes — this is what `Makefile.dut` uses to build `ALL_TESTS`, so
adding/removing coverage is done by editing `spec/obi_features.yaml` or a
DUT's `config.yaml`, never the Makefile.

## Layout

```
fits/
├── spec/
│   ├── OBI.md               OBI v1.6.0 prose specification
│   ├── obi.yaml              Port structure spec
│   └── obi_features.yaml     Feature model: params, constraints, requirements
├── if/                        obi_pkg.sv (standalone) + obi_if.sv (SV interface)
├── vip/                        OBI agent/driver/monitor/checker/scoreboard + obi_cfg.py
├── tests/                      Protocol + functional test modules and envs
└── duts/<name>/
    ├── dut_top.sv             Flat-port OBI wrapper for the IP
    ├── config.yaml            OBI params + capabilities + extra_port_init
    ├── Makefile.dut            VERILOG_SOURCES; ALL_TESTS derived via obi_cfg.py
    └── tests/                  Optional DUT-specific base test overrides (see duts/clint/tests/)
```

## Adding a new IP

1. `duts/<name>/dut_top.sv` — flat-port OBI wrapper around the IP.
2. `duts/<name>/config.yaml` — OBI parameters, `capabilities` (e.g.
   `is_memory`), and `extra_port_init` for any non-OBI ports the DUT needs
   tied off before reset.
3. `duts/<name>/Makefile.dut` — `VERILOG_SOURCES`/`COMPILE_ARGS`, plus
   `ALL_TESTS` derived via `obi_cfg.py --list-tests` (copy the pattern from
   `duts/sram/Makefile.dut` or `duts/clint/Makefile.dut`).
4. If the IP has non-standard OBI timing or extra ports, add a DUT-specific
   base test under `duts/<name>/tests/` overriding `BaseTest.ENV_CLASS` (see
   `duts/clint/tests/base_test_clint.py` for an example).
5. `make DUT=<name>` — the test list and coverage are derived automatically;
   no manual list to update.

## Acknowledgment

This work has been developed within the DI-FITS project, funded by
the German Federal Ministry of Research, Technology, and Space (BMFTR)
under contracts 16ME1166K, 16ME1167, 16ME1168, and 16ME1169.
