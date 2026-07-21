# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0

"""Functional write-then-read compliance test.

Requirement (functional correctness):
  Data written to an address via an OBI write transaction must be returned
  verbatim by a subsequent OBI read to the same address.

The scoreboard's reference model handles the checking; this test only needs
to issue the right sequence of transactions.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cocotb
from pyuvm import uvm_root, UVMError, uvm_sequence

from .base_test       import BaseTest
from vip.obi_seq_item import ObiSeqItem


PATTERNS = [
    (0x000, 0xDEAD_BEEF),
    (0x004, 0xCAFE_BABE),
    (0x008, 0x0000_0000),
    (0x00C, 0xFFFF_FFFF),
    (0x010, 0x5A5A_5A5A),
    (0x014, 0xA5A5_A5A5),
]


class WriteReadSeq(uvm_sequence):
    """Write all PATTERNS, then read them back and verify via scoreboard."""

    async def body(self):
        # --- Write phase ---
        for addr, data in PATTERNS:
            item = ObiSeqItem.write(addr=addr, data=data)
            await self.start_item(item)
            await self.finish_item(item)
            if item.err:
                raise UVMError(f"WR-RD: unexpected err=1 on write to 0x{addr:08x}")

        # --- Read phase (scoreboard checks rdata against reference model) ---
        for addr, _ in PATTERNS:
            item = ObiSeqItem.read(addr=addr)
            await self.start_item(item)
            await self.finish_item(item)
            if item.err:
                raise UVMError(f"WR-RD: unexpected err=1 on read from 0x{addr:08x}")


class TestWriteRead(BaseTest):

    async def main(self):
        seq = WriteReadSeq("wr_rd")
        await seq.start(self.env.agent.seqr)
        self.logger.info("WRITE-READ: PASS – all readback values matched reference model")


@cocotb.test()
async def test_write_read(dut):
    """Write then read: rdata must equal previously written data."""
    await uvm_root().run_test("TestWriteRead")
