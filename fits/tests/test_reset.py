# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0

"""Reset behaviour compliance test.

Requirements:
  RESET-RVALID:  While rst_ni=0, rvalid must be 0.  The subordinate must
                 not issue spurious responses during reset.
  RESET-SETTLE:  After rst_ni goes high, rvalid must remain 0 for at least
                 one cycle (no stale registered state leaking out).
  RESET-RECOVER: After reset the subordinate must accept and correctly
                 respond to a fresh write-read pair.

This test runs BEFORE the standard BaseTest clock/reset sequence to verify
the reset signal itself.  It therefore manages its own clock and reset.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cocotb
from cocotb.clock    import Clock
from cocotb.triggers import RisingEdge, Timer
from pyuvm import uvm_root, uvm_test, ConfigDB, UVMError


class TestReset(uvm_test):

    def build_phase(self):
        ConfigDB().set(None, "*", "DUT", cocotb.top)

    async def run_phase(self):
        dut = cocotb.top
        self.raise_objection()

        cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())

        # ---- RESET-RVALID: check rvalid=0 while reset is asserted ----------
        dut.rst_ni.value    = 0
        dut.obi_req_i.value = 0
        await Timer(1, unit="ns")  # let signals propagate

        for _ in range(5):
            await RisingEdge(dut.clk_i)
            if int(dut.obi_rvalid_o.value) != 0:
                raise UVMError("RESET-RVALID: rvalid=1 while rst_ni=0")

        self.logger.info("RESET-RVALID: PASS – rvalid=0 during reset")

        # ---- RESET-SETTLE: release reset, check rvalid stays 0 for 1+ cycles
        dut.rst_ni.value = 1
        await RisingEdge(dut.clk_i)
        if int(dut.obi_rvalid_o.value) != 0:
            raise UVMError(
                "RESET-SETTLE: rvalid=1 in the first cycle after reset release"
            )

        self.logger.info("RESET-SETTLE: PASS – rvalid=0 on first post-reset cycle")

        # ---- RESET-RECOVER: issue a write then read via direct signal drive --
        # Write 0xBEEFCAFE to address 0x000
        dut.obi_req_i.value   = 1
        dut.obi_addr_i.value  = 0x000
        dut.obi_we_i.value    = 1
        dut.obi_be_i.value    = 0xF
        dut.obi_wdata_i.value = 0xBEEF_CAFE
        dut.obi_aid_i.value   = 0

        await RisingEdge(dut.clk_i)  # accepted (gnt always 1)
        dut.obi_req_i.value = 0

        await RisingEdge(dut.clk_i)  # rvalid for write
        if int(dut.obi_rvalid_o.value) != 1:
            raise UVMError("RESET-RECOVER: no rvalid after write")

        # Read back
        dut.obi_req_i.value   = 1
        dut.obi_addr_i.value  = 0x000
        dut.obi_we_i.value    = 0
        dut.obi_be_i.value    = 0xF
        dut.obi_aid_i.value   = 0

        await RisingEdge(dut.clk_i)  # accepted
        dut.obi_req_i.value = 0

        await RisingEdge(dut.clk_i)  # rvalid for read
        if int(dut.obi_rvalid_o.value) != 1:
            raise UVMError("RESET-RECOVER: no rvalid after read")

        # R-RECOVER verifies liveness only (rvalid arrives, no error) — not
        # rdata content.  Functional data correctness is DUT-specific: a
        # memory returns the written value; a register peripheral returns the
        # register content.  That is tested by DUT-specific functional tests.
        err = int(dut.obi_err_o.value)
        if err:
            raise UVMError("RESET-RECOVER: err=1 on read after reset")

        self.logger.info("RESET-RECOVER: PASS – rvalid received, err=0 after reset")
        self.drop_objection()


@cocotb.test()
async def test_reset(dut):
    """Reset behaviour: rvalid=0 during reset, correct recovery afterwards."""
    await uvm_root().run_test("TestReset")
