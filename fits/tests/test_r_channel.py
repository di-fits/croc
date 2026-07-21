# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0

"""R-channel compliance tests.

Requirements covered:
  R-4   : The response channel R shall use a two-way control (rvalid+rready).
  R-4.1 : Subordinate asserts rvalid to indicate valid response phase signals.
  R-4.1.2: Subordinate shall not de-assert rvalid before rready=1.
            With UseRReady=0 (rready=1 always), each rvalid pulse is exactly
            1 cycle long (accepted in the same cycle it is asserted).
  R-5   : Response phase shall not start before address phase completes.
            rvalid must be 0 in the cycle where req&gnt=1.

Note: the ObiProtocolChecker in ObiComplianceEnv checks R-5 on every cycle
automatically.  The tests below add focused, direct signal-level verification
with explicit pass/fail messages tied to requirement numbers.

DUT assumptions (dut_top.sv):
  UseRReady = 0  → rready is internally tied to 1; response phase = 1 cycle
  CombGnt   = 0  → gnt is registered, SRAM always grants (gnt=1 constant)
  Latency   = 1  → rvalid appears 1 cycle after req&gnt=1
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cocotb
from cocotb.triggers import RisingEdge
from pyuvm import uvm_root, UVMError

from .base_test import BaseTest

MAX_RVALID_WAIT = 16   # maximum cycles to wait for rvalid after gnt


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _wait_for_rvalid(dut, timeout_cycles: int, context: str) -> None:
    """Wait for rvalid=1; raise UVMError if it does not arrive in time."""
    for _ in range(timeout_cycles):
        await RisingEdge(dut.clk_i)
        if int(dut.obi_rvalid_o.value) == 1:
            return
    raise UVMError(
        f"R-4.1 LIVENESS [{context}]: rvalid did not assert within "
        f"{timeout_cycles} cycles after gnt"
    )


async def _drive_achannel(dut, addr: int, we: int, be: int, wdata: int, aid: int):
    """Present an A-channel transfer and wait for gnt, returning the cycle count."""
    dut.obi_req_i.value   = 1
    dut.obi_addr_i.value  = addr
    dut.obi_we_i.value    = we
    dut.obi_be_i.value    = be
    dut.obi_wdata_i.value = wdata
    dut.obi_aid_i.value   = aid

    for cycle in range(MAX_RVALID_WAIT):
        await RisingEdge(dut.clk_i)
        gnt    = int(dut.obi_gnt_o.value)
        rvalid = int(dut.obi_rvalid_o.value)

        if gnt:
            # R-5 check: rvalid must NOT be 1 in this same cycle
            if rvalid:
                raise UVMError(
                    f"R-5 VIOLATION: rvalid=1 in the same cycle as req&gnt=1 "
                    f"(addr=0x{addr:08x}); response phase cannot start before "
                    f"address phase completes"
                )
            dut.obi_req_i.value = 0
            return cycle + 1

    raise UVMError(
        f"R-4 LIVENESS: gnt not received within {MAX_RVALID_WAIT} cycles "
        f"for addr=0x{addr:08x}"
    )


# ---------------------------------------------------------------------------
# Test classes
# ---------------------------------------------------------------------------

class TestR5ResponseTiming(BaseTest):
    """R-5: rvalid must not appear in the same cycle as req&gnt=1.

    For each of N transfers:
      1. Assert req and wait for gnt.
      2. In the exact clock edge where gnt=1, sample rvalid → must be 0.
      3. Wait one more cycle; rvalid should now be 1 (1-cycle SRAM latency).

    The ObiProtocolChecker also verifies R-5 in parallel; this test adds an
    explicit diagnostic message at the test level.
    """

    async def main(self):
        dut = cocotb.top

        TRANSFERS = [
            (0x000, 1, 0xF, 0xDEAD_BEEF, 0),
            (0x004, 1, 0xF, 0xCAFE_BABE, 0),
            (0x008, 0, 0xF, 0x00000000,  0),   # read
        ]

        # --- Write initial data so reads return known values ---
        for addr, _, _, wdata, aid in TRANSFERS:
            dut.obi_req_i.value   = 1
            dut.obi_addr_i.value  = addr
            dut.obi_we_i.value    = 1
            dut.obi_be_i.value    = 0xF
            dut.obi_wdata_i.value = wdata
            dut.obi_aid_i.value   = aid
            # Wait for gnt
            while True:
                await RisingEdge(dut.clk_i)
                if int(dut.obi_gnt_o.value) == 1:
                    break
            dut.obi_req_i.value = 0
            # Consume rvalid
            await _wait_for_rvalid(dut, MAX_RVALID_WAIT, f"setup write 0x{addr:03x}")

        # --- R-5 specific checks ---
        for idx, (addr, we, be, wdata, aid) in enumerate(TRANSFERS):
            gnt_cycle = await _drive_achannel(dut, addr, we, be, wdata, aid)
            self.logger.info(
                f"R-5 [{idx}]: gnt received at cycle {gnt_cycle}; "
                f"rvalid=0 confirmed in same cycle — R-5 PASS"
            )

            # After gnt, rvalid must arrive (R-4.1 liveness)
            await _wait_for_rvalid(dut, MAX_RVALID_WAIT, f"txn[{idx}]")
            self.logger.info(f"R-4.1 [{idx}]: rvalid received — liveness PASS")

        self.logger.info("TestR5ResponseTiming: ALL checks PASSED")


class TestR4RvalidStability(BaseTest):
    """R-4.1.2 (UseRReady=0 interpretation): rvalid must not de-assert before
    the response is consumed.  With rready=1 always, each rvalid pulse must be
    exactly 1 cycle long — it is consumed the moment it is asserted, so it
    MUST de-assert the next cycle.

    Test:
      For each transaction sample rvalid over 3 cycles after gnt and verify:
        - Cycle N+1 (after gnt at N): rvalid=1
        - Cycle N+2: rvalid=0 (response consumed, no spurious re-assertion)
    """

    async def main(self):
        dut = cocotb.top

        ADDRS = [0x000, 0x004, 0x008]

        # Write known data
        for addr in ADDRS:
            await self._do_seq_write(dut, addr, 0xA000_0000 | (addr >> 2))

        for idx, addr in enumerate(ADDRS):
            # Issue a read
            dut.obi_req_i.value  = 1
            dut.obi_addr_i.value = addr
            dut.obi_we_i.value   = 0
            dut.obi_be_i.value   = 0xF
            dut.obi_aid_i.value  = 0

            # Wait for gnt (should be immediate)
            for _ in range(MAX_RVALID_WAIT):
                await RisingEdge(dut.clk_i)
                if int(dut.obi_gnt_o.value):
                    break
            dut.obi_req_i.value = 0

            # Cycle after gnt: rvalid should arrive
            await RisingEdge(dut.clk_i)
            rv = int(dut.obi_rvalid_o.value)
            if rv != 1:
                raise UVMError(
                    f"R-4.1 [{idx}]: rvalid=0 one cycle after gnt for addr=0x{addr:08x}"
                )

            # Cycle after acceptance: rvalid must have de-asserted
            # (rready=1 so response was consumed; R-4.1.2 satisfied)
            await RisingEdge(dut.clk_i)
            rv_next = int(dut.obi_rvalid_o.value)
            if rv_next != 0:
                raise UVMError(
                    f"R-4.1.2 [{idx}]: rvalid still=1 two cycles after gnt for "
                    f"addr=0x{addr:08x}; with UseRReady=0 (rready=1 always) the "
                    f"response was accepted, rvalid must de-assert the next cycle"
                )

            self.logger.info(f"R-4.1.2 [{idx}]: rvalid pulse is exactly 1 cycle — PASS")

        self.logger.info("TestR4RvalidStability: ALL checks PASSED")

    async def _do_seq_write(self, dut, addr: int, data: int):
        dut.obi_req_i.value   = 1
        dut.obi_addr_i.value  = addr
        dut.obi_we_i.value    = 1
        dut.obi_be_i.value    = 0xF
        dut.obi_wdata_i.value = data
        dut.obi_aid_i.value   = 0
        while True:
            await RisingEdge(dut.clk_i)
            if int(dut.obi_gnt_o.value):
                break
        dut.obi_req_i.value = 0
        await _wait_for_rvalid(dut, MAX_RVALID_WAIT, f"setup write 0x{addr:03x}")


class TestR4IdleRvalid(BaseTest):
    """Idle-bus sanity: rvalid must be 0 when no transactions are in flight.

    Issue N transactions, wait for all to complete, then observe the bus for
    IDLE_CYCLES cycles and assert rvalid is 0 throughout.
    """

    IDLE_CYCLES = 20

    async def main(self):
        dut = cocotb.top

        # Issue a few transactions
        for addr in [0x000, 0x004]:
            dut.obi_req_i.value   = 1
            dut.obi_addr_i.value  = addr
            dut.obi_we_i.value    = 1
            dut.obi_be_i.value    = 0xF
            dut.obi_wdata_i.value = 0x1234_5678
            dut.obi_aid_i.value   = 0
            while True:
                await RisingEdge(dut.clk_i)
                if int(dut.obi_gnt_o.value):
                    break
            dut.obi_req_i.value = 0
            await _wait_for_rvalid(dut, MAX_RVALID_WAIT, f"setup 0x{addr:03x}")

        # Bus is now idle; observe
        for cycle in range(self.IDLE_CYCLES):
            await RisingEdge(dut.clk_i)
            rv = int(dut.obi_rvalid_o.value)
            if rv:
                raise UVMError(
                    f"R-4.1 IDLE: rvalid=1 at idle cycle {cycle} with no "
                    f"outstanding transactions (spurious response)"
                )

        self.logger.info(
            f"R-4.1 IDLE: rvalid=0 for {self.IDLE_CYCLES} idle cycles — PASS"
        )


# ---------------------------------------------------------------------------
# cocotb entry points
# ---------------------------------------------------------------------------

@cocotb.test()
async def test_r5_response_timing(dut):
    """R-5: rvalid must be 0 in the cycle where req&gnt=1."""
    await uvm_root().run_test("TestR5ResponseTiming")


@cocotb.test()
async def test_r4_rvalid_stability(dut):
    """R-4.1.2: rvalid pulse is exactly 1 cycle (UseRReady=0 interpretation)."""
    await uvm_root().run_test("TestR4RvalidStability")


@cocotb.test()
async def test_r4_idle_rvalid(dut):
    """R-4.1: rvalid=0 when no transactions are in flight (idle bus check)."""
    await uvm_root().run_test("TestR4IdleRvalid")
