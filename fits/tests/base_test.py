"""Base test class.

Provides:
  - clock generation (10 ns period)
  - reset sequence (active-low, 5 cycles)
  - DUT handle registration in ConfigDB
  - ObiComplianceEnv instantiation

All compliance tests inherit from BaseTest.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cocotb
from cocotb.clock    import Clock
from cocotb.triggers import RisingEdge, Timer

from pyuvm import uvm_test, ConfigDB

from .compliance_env import ObiComplianceEnv


class BaseTest(uvm_test):

    def build_phase(self):
        ConfigDB().set(None, "*", "DUT", cocotb.top)
        self.env = ObiComplianceEnv("env", self)

    async def run_phase(self):
        dut = cocotb.top
        self.raise_objection()

        # Clock: 10 ns period (100 MHz)
        cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())

        # Reset: assert for 5 cycles, then release
        dut.rst_ni.value    = 0
        dut.obi_req_i.value = 0
        await Timer(50, unit="ns")
        dut.rst_ni.value = 1
        await RisingEdge(dut.clk_i)  # settle one cycle after reset

        await self.main()

        # Drain: a few idle cycles so monitors can process last response
        for _ in range(10):
            await RisingEdge(dut.clk_i)

        self.drop_objection()

    async def main(self):
        """Override in subclass to run the test body."""
        pass
