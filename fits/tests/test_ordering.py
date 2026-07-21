# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0

"""In-order response compliance tests.

Requirement covered:
  R-6 : Response phase transfers shall be sent in the same order as their
        corresponding address phase transfers.

        "OBI links are in order, i.e. the response phase transfers are sent in
         the same order as their corresponding address phase transfers were
         issued."

Test strategy:

  The DUT has IdWidth=1, so aid/rid are 1-bit (valid values: 0 and 1).
  The ObiProtocolChecker verifies R-10 (rid mirrors aid) using a FIFO — any
  out-of-order response would cause a rid mismatch and be caught there.
  These tests add a complementary direct verification:

  1. Sequential ordering  (TestR6SequentialOrder)
     Issue N transactions with alternating aid=0/1 sequentially (wait for each
     rvalid before issuing the next).  Verify each rid matches the issued aid.

  2. Back-to-back pipelining (TestR6PipelinedOrder)
     Issue 2 transactions back-to-back (T0 then T1 without waiting for T0's
     rvalid).  Both share IdWidth=1 so aid toggles between 0 and 1.
     Verify the two rvalid pulses arrive in the order T0 then T1 (rid=0, rid=1).

     If the DUT only supports 1 outstanding (gnt de-asserts while rvalid is
     pending), this test falls back gracefully to sequential ordering — still
     a valid R-6 test, it just skips the pipelining aspect.

DUT config: UseRReady=0, CombGnt=0, IdWidth=1, SRAM Latency=1.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cocotb
from cocotb.triggers import RisingEdge
from pyuvm import uvm_root, UVMError

from .base_test import BaseTest

MAX_WAIT = 32   # max cycles to wait for gnt or rvalid


# ---------------------------------------------------------------------------
# Helpers shared by both tests
# ---------------------------------------------------------------------------

async def _write_n(dut, transactions):
    """Write a list of (addr, data, aid) sequentially, wait for each rvalid."""
    for addr, data, aid in transactions:
        dut.obi_req_i.value   = 1
        dut.obi_addr_i.value  = addr
        dut.obi_we_i.value    = 1
        dut.obi_be_i.value    = 0xF
        dut.obi_wdata_i.value = data
        dut.obi_aid_i.value   = aid
        for _ in range(MAX_WAIT):
            await RisingEdge(dut.clk_i)
            if int(dut.obi_gnt_o.value):
                break
        dut.obi_req_i.value = 0
        for _ in range(MAX_WAIT):
            await RisingEdge(dut.clk_i)
            if int(dut.obi_rvalid_o.value):
                break


# ---------------------------------------------------------------------------

class TestR6SequentialOrder(BaseTest):
    """R-6: sequential transactions — verify rid matches aid for each response.

    Sequence:
      Write addr=0x000 aid=0  → expect rid=0
      Write addr=0x004 aid=1  → expect rid=1
      Read  addr=0x000 aid=0  → expect rid=0, rdata=written_value
      Read  addr=0x004 aid=1  → expect rid=1, rdata=written_value
      (repeat with swapped aid order to test both values)
    """

    async def main(self):
        dut = cocotb.top

        WRITES = [
            (0x000, 0xDEAD_BEEF, 0),
            (0x004, 0xCAFE_BABE, 1),
            (0x008, 0x1234_5678, 0),
            (0x00C, 0xA5A5_A5A5, 1),
        ]

        # --- Write phase (sequential) ---
        for addr, data, aid in WRITES:
            dut.obi_req_i.value   = 1
            dut.obi_addr_i.value  = addr
            dut.obi_we_i.value    = 1
            dut.obi_be_i.value    = 0xF
            dut.obi_wdata_i.value = data
            dut.obi_aid_i.value   = aid

            gnt_ok = False
            for _ in range(MAX_WAIT):
                await RisingEdge(dut.clk_i)
                if int(dut.obi_gnt_o.value):
                    gnt_ok = True
                    break
            if not gnt_ok:
                raise UVMError(f"R-6 WRITE: gnt timeout addr=0x{addr:08x}")
            dut.obi_req_i.value = 0

            # Wait for rvalid and check rid
            for _ in range(MAX_WAIT):
                await RisingEdge(dut.clk_i)
                if int(dut.obi_rvalid_o.value):
                    rid = int(dut.obi_rid_o.value)
                    if rid != aid:
                        raise UVMError(
                            f"R-6/R-10 WRITE: addr=0x{addr:08x} aid={aid} "
                            f"but rid={rid} (out of order or wrong id)"
                        )
                    break
            else:
                raise UVMError(f"R-6 WRITE: rvalid timeout addr=0x{addr:08x}")

            self.logger.info(f"R-6 WRITE: addr=0x{addr:03x} aid={aid} rid={rid} — PASS")

        # --- Read phase (sequential, verify rdata too) ---
        for addr, expected_data, aid in WRITES:
            dut.obi_req_i.value  = 1
            dut.obi_addr_i.value = addr
            dut.obi_we_i.value   = 0
            dut.obi_be_i.value   = 0xF
            dut.obi_aid_i.value  = aid

            gnt_ok = False
            for _ in range(MAX_WAIT):
                await RisingEdge(dut.clk_i)
                if int(dut.obi_gnt_o.value):
                    gnt_ok = True
                    break
            if not gnt_ok:
                raise UVMError(f"R-6 READ: gnt timeout addr=0x{addr:08x}")
            dut.obi_req_i.value = 0

            for _ in range(MAX_WAIT):
                await RisingEdge(dut.clk_i)
                if int(dut.obi_rvalid_o.value):
                    rid   = int(dut.obi_rid_o.value)
                    rdata = int(dut.obi_rdata_o.value)
                    if rid != aid:
                        raise UVMError(
                            f"R-6/R-10 READ: addr=0x{addr:08x} aid={aid} "
                            f"but rid={rid}"
                        )
                    if rdata != expected_data:
                        raise UVMError(
                            f"R-6 READ FUNC: addr=0x{addr:08x} "
                            f"expected=0x{expected_data:08x} got=0x{rdata:08x}"
                        )
                    break
            else:
                raise UVMError(f"R-6 READ: rvalid timeout addr=0x{addr:08x}")

            self.logger.info(
                f"R-6 READ:  addr=0x{addr:03x} aid={aid} rid={rid} "
                f"rdata=0x{rdata:08x} — PASS"
            )

        self.logger.info("TestR6SequentialOrder: ALL checks PASSED")


class TestR6PipelinedOrder(BaseTest):
    """R-6: back-to-back pipelined transfers — responses must maintain order.

    Issues 2 A-channel transfers without waiting for the first rvalid, then
    collects 2 rvalids and verifies ordering via rid.

    Protocol flow (expected with 1-cycle SRAM latency, gnt=1 always):
      Cycle 0: req=1, addr=T0, aid=0 → gnt=1 (T0 accepted), rvalid=0 (R-5)
      Cycle 1: req=1, addr=T1, aid=1 → gnt=1 (T1 accepted), rvalid=1 T0 response
               T0 rvalid sampled; immediately continue waiting for T1 rvalid
      Cycle 2: rvalid=1 → T1 response, rid=1

    If the DUT does not grant T1 until T0's rvalid is consumed (single-outstanding
    device), the test falls back to sequential order — still R-6 compliant.
    """

    async def main(self):
        dut = cocotb.top

        # Pre-fill addresses so reads return known data
        SETUP = [
            (0x200, 0xAABB_CCDD),
            (0x204, 0x1122_3344),
        ]
        await _write_n(dut, [(a, d, 0) for a, d in SETUP])

        addr0, _exp0 = SETUP[0]
        addr1, exp1  = SETUP[1]

        # ---- Issue T0 (aid=0, read addr0) ----
        dut.obi_req_i.value  = 1
        dut.obi_addr_i.value = addr0
        dut.obi_we_i.value   = 0
        dut.obi_be_i.value   = 0xF
        dut.obi_aid_i.value  = 0

        # ---- Phase 1: accept T0 then immediately pipeline T1 ----
        #
        # Timing with 1-cycle SRAM latency (gnt=1 always):
        #   Cycle N  : req=1/aid=0 → gnt=1 (T0 accepted), rvalid=0
        #   Cycle N+1: req=1/aid=1 → gnt=1 (T1 accepted), rvalid=1 (T0 response)
        #
        # T0's rvalid may arrive in the exact same cycle T1 is accepted.
        # We MUST capture it here; the response-collection loop below starts
        # from the NEXT clock edge, so it would otherwise miss T0's response.

        t0_granted = False
        # Responses captured during the acceptance phase (before collection loop)
        prefetched: list = []

        for _ in range(MAX_WAIT):
            await RisingEdge(dut.clk_i)
            gnt    = int(dut.obi_gnt_o.value)
            rvalid = int(dut.obi_rvalid_o.value)

            if gnt and not t0_granted:
                t0_granted = True
                self.logger.info("R-6 PIPELINE: T0 (aid=0) accepted")
                # Immediately switch to T1 (back-to-back pipelining)
                dut.obi_req_i.value  = 1
                dut.obi_addr_i.value = addr1
                dut.obi_we_i.value   = 0
                dut.obi_be_i.value   = 0xF
                dut.obi_aid_i.value  = 1

            elif t0_granted:
                # T1 gnt arrived
                if gnt:
                    self.logger.info("R-6 PIPELINE: T1 (aid=1) accepted")
                    dut.obi_req_i.value = 0
                    # Capture T0's rvalid if it coincides with T1's acceptance
                    # (common with 1-cycle SRAM: T0 response and T1 grant same cycle)
                    if rvalid:
                        prefetched.append({
                            "rid":   int(dut.obi_rid_o.value),
                            "rdata": int(dut.obi_rdata_o.value),
                            "err":   int(dut.obi_err_o.value),
                        })
                        self.logger.info(
                            f"R-6 PIPELINE: T0 rvalid captured alongside T1 grant "
                            f"(rid={prefetched[-1]['rid']})"
                        )
                    break

                # gnt not yet asserted for T1 — DUT is stalling
                if rvalid:
                    # T0's rvalid arrived before T1's gnt (non-pipelining DUT)
                    rid0 = int(dut.obi_rid_o.value)
                    self.logger.info(
                        f"R-6 PIPELINE: T0 rvalid received before T1 gnt (rid={rid0}); "
                        f"DUT appears non-pipelining — continuing sequentially"
                    )
                    if rid0 != 0:
                        raise UVMError(
                            f"R-6/R-10: expected rid=0 for T0 but got rid={rid0}"
                        )
                    # Wait for T1 gnt
                    for _ in range(MAX_WAIT):
                        await RisingEdge(dut.clk_i)
                        if int(dut.obi_gnt_o.value):
                            self.logger.info("R-6 PIPELINE (seq fallback): T1 accepted")
                            dut.obi_req_i.value = 0
                            break
                    else:
                        raise UVMError("R-6 PIPELINE (seq fallback): T1 gnt timeout")
                    # Collect T1 rvalid
                    for _ in range(MAX_WAIT):
                        await RisingEdge(dut.clk_i)
                        if int(dut.obi_rvalid_o.value):
                            rid1   = int(dut.obi_rid_o.value)
                            rdata1 = int(dut.obi_rdata_o.value)
                            if rid1 != 1:
                                raise UVMError(
                                    f"R-6/R-10: expected rid=1 for T1 but got rid={rid1}"
                                )
                            if rdata1 != exp1:
                                raise UVMError(
                                    f"R-6 FUNC: addr=0x{addr1:08x} "
                                    f"expected=0x{exp1:08x} got=0x{rdata1:08x}"
                                )
                            self.logger.info(
                                f"R-6 (seq fallback): T1 rid={rid1} rdata=0x{rdata1:08x} — PASS"
                            )
                            self.logger.info("TestR6PipelinedOrder: PASS (sequential fallback)")
                            return
                    raise UVMError("R-6 PIPELINE (seq fallback): T1 rvalid timeout")
        else:
            raise UVMError("R-6 PIPELINE: T1 gnt timeout")

        # ---- Phase 2: collect remaining rvalids ----
        # Start with anything captured during Phase 1 (e.g. T0's rvalid that
        # arrived on the same cycle as T1's gnt).
        collected = list(prefetched)
        for _ in range(MAX_WAIT * 2):
            if len(collected) == 2:
                break
            await RisingEdge(dut.clk_i)
            if int(dut.obi_rvalid_o.value):
                collected.append({
                    "rid":   int(dut.obi_rid_o.value),
                    "rdata": int(dut.obi_rdata_o.value),
                    "err":   int(dut.obi_err_o.value),
                })
        if len(collected) != 2:
            raise UVMError(
                f"R-6 PIPELINE: only {len(collected)}/2 rvalids received"
            )

        # Verify ordering: first rvalid → rid=0 (T0), second → rid=1 (T1)
        r0, r1 = collected

        if r0["rid"] != 0:
            raise UVMError(
                f"R-6 PIPELINE: first response has rid={r0['rid']}, "
                f"expected rid=0 (T0 was issued first — R-6 violation)"
            )
        if r1["rid"] != 1:
            raise UVMError(
                f"R-6 PIPELINE: second response has rid={r1['rid']}, "
                f"expected rid=1 (T1 was issued second)"
            )

        self.logger.info(
            f"R-6 PIPELINE: responses in order "
            f"[rid={r0['rid']} rdata=0x{r0['rdata']:08x}] → "
            f"[rid={r1['rid']} rdata=0x{r1['rdata']:08x}] — PASS"
        )
        self.logger.info("TestR6PipelinedOrder: ALL checks PASSED")


# ---------------------------------------------------------------------------
# cocotb entry points
# ---------------------------------------------------------------------------

@cocotb.test()
async def test_r6_sequential_order(dut):
    """R-6: sequential transfers — rid must match aid in submission order."""
    await uvm_root().run_test("TestR6SequentialOrder")


@cocotb.test()
async def test_r6_pipelined_order(dut):
    """R-6: back-to-back pipelined transfers — responses must maintain order."""
    await uvm_root().run_test("TestR6PipelinedOrder")
