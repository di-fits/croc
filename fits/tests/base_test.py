# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0

"""Base test class.

Provides:
  - OBI configuration loading from OBI_DUT_CONFIG env var
  - ConfigDB injection of DUT handle and ObiCfg
  - Non-OBI port initialization (extra_port_init from config.yaml)
  - Clock generation (10 ns period)
  - Reset sequence (active-low, 5 cycles)
  - OBI compliance environment instantiation

All compliance tests inherit from BaseTest.

Environment selection
---------------------
The default environment is ObiProtocolEnv (agent + cycle-accurate checker,
no memory scoreboard).  This works for any OBI subordinate regardless of
what the DUT does with data.

To use the memory-model scoreboard (ObiMemComplianceEnv), set ENV_CLASS
explicitly in the test class:

    class MyTest(BaseTest):
        ENV_CLASS = ObiMemComplianceEnv

ENV_CLASS = None (default) selects ObiProtocolEnv unconditionally.
The is_memory capability only controls which test *modules* are selected
by the Makefile — it does not auto-switch the environment, to prevent
cross-test scoreboard contamination in single-simulation cocotb runs.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cocotb
from cocotb.clock    import Clock
from cocotb.triggers import RisingEdge, Timer

from pyuvm import uvm_test, ConfigDB

from vip.obi_cfg       import ObiCfg, cfg_from_env
from .compliance_env   import ObiProtocolEnv


class BaseTest(uvm_test):

    # Set to ObiMemComplianceEnv in tests that need the memory scoreboard.
    # None → use ObiProtocolEnv (safe default for any OBI subordinate).
    ENV_CLASS = None

    def build_phase(self):
        # --- Load OBI configuration ----------------------------------------
        # OBI_DUT_CONFIG is exported by the Makefile; absent → safe defaults.
        self.cfg: ObiCfg = cfg_from_env()

        # Inject into ConfigDB so all VIP components (checker, driver, …)
        # can retrieve it without needing a direct reference.
        ConfigDB().set(None, "*", "DUT",     cocotb.top)
        ConfigDB().set(None, "*", "OBI_CFG", self.cfg)

        # --- Instantiate compliance environment ----------------------------
        env_cls = self.ENV_CLASS if self.ENV_CLASS is not None else ObiProtocolEnv
        self.env = env_cls("env", self)

    async def run_phase(self):
        dut = cocotb.top
        self.raise_objection()

        # Clock: 10 ns period (100 MHz)
        cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())

        # --- Drive non-OBI ports to safe values BEFORE reset ---------------
        # Each DUT config.yaml can specify extra_port_init: {port: value}.
        # This replaces the manual rtc_i=0 in ClintBaseTest and makes all
        # DUT-specific port init declarative.
        for port_name, port_val in self.cfg.extra_port_init.items():
            try:
                getattr(dut, port_name).value = port_val
            except AttributeError:
                self.logger.warning(
                    f"extra_port_init: port '{port_name}' not found on DUT"
                )

        # Reset: assert for 5 cycles, then release
        dut.rst_ni.value    = 0
        dut.obi_req_i.value = 0
        await Timer(50, unit="ns")
        dut.rst_ni.value = 1
        await RisingEdge(dut.clk_i)   # settle one cycle after reset

        await self.main()

        # Drain: a few idle cycles so monitors can process the last response
        for _ in range(10):
            await RisingEdge(dut.clk_i)

        self.drop_objection()

    async def main(self):
        """Override in subclass to run the test body."""
        pass
