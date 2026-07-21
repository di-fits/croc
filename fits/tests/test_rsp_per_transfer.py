# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0

"""RSP-PER-TRANSFER compliance test.

Requirement:
  Every accepted A-channel transfer (req & gnt = 1 on a rising clock edge)
  must produce exactly one rvalid on the R-channel.  No rvalid without a
  preceding accepted transfer.

Strategy:
  Use the OBI agent to issue N transactions through the proper UVM path.
  A lightweight monitor wrapper counts (a) accepted transfers and
  (b) rvalid assertions independently.  At the end both counts must match.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cocotb
from cocotb.triggers import RisingEdge
from pyuvm import uvm_root, UVMError, uvm_sequence

from .base_test     import BaseTest
from vip.obi_seq_item import ObiSeqItem

NUM_TRANSACTIONS = 20


class MultiWriteSeq(uvm_sequence):

    async def body(self):
        for i in range(NUM_TRANSACTIONS):
            item = ObiSeqItem.write(addr=i * 4, data=0xA000_0000 + i)
            await self.start_item(item)
            await self.finish_item(item)
            # err is not checked here: R-5/rsp-per-transfer only verifies that
            # each accepted A-channel transfer produces exactly one rvalid.
            # Whether err=0 or err=1 is a functional property of the DUT, not
            # a protocol requirement tested here.


class TestRspPerTransfer(BaseTest):

    async def main(self):
        dut = cocotb.top

        # Count accepted A-channel transfers and rvalid assertions on the side
        accepted_count  = 0
        rvalid_count    = 0
        stop_monitoring = False

        async def bus_counter():
            nonlocal accepted_count, rvalid_count
            while not stop_monitoring:
                await RisingEdge(dut.clk_i)
                if int(dut.obi_req_i.value) and int(dut.obi_gnt_o.value):
                    accepted_count += 1
                if int(dut.obi_rvalid_o.value):
                    rvalid_count += 1

        monitor_task = cocotb.start_soon(bus_counter())

        # Run the sequence through the agent
        seq = MultiWriteSeq("multi_write")
        await seq.start(self.env.agent.seqr)

        # Let the last rvalid arrive before stopping the counter
        for _ in range(5):
            await RisingEdge(dut.clk_i)
        stop_monitoring = True

        # CHECK: accepted == rvalid
        if accepted_count != rvalid_count:
            raise UVMError(
                f"RSP-PER-TRANSFER: accepted={accepted_count} "
                f"rvalid={rvalid_count} (mismatch)"
            )

        if accepted_count != NUM_TRANSACTIONS:
            raise UVMError(
                f"RSP-PER-TRANSFER: expected {NUM_TRANSACTIONS} accepted "
                f"transfers, counted {accepted_count}"
            )

        self.logger.info(
            f"RSP-PER-TRANSFER: PASS – {accepted_count} transfers, "
            f"{rvalid_count} responses (match)"
        )


@cocotb.test()
async def test_rsp_per_transfer(dut):
    """Each accepted A-channel transfer produces exactly one rvalid."""
    await uvm_root().run_test("TestRspPerTransfer")
