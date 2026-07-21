# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0

"""Byte-enable (be) compliance test.

Requirement:
  An OBI write with be=0b0001 must update only byte 0 (LSB) of the target
  word; the remaining bytes must be preserved from the previous write.

Test matrix:
  1. Fill word at addr 0 with 0xFFFF_FFFF (be=0xF).
  2. Write 0x0000_0000 to addr 0 with each individual be bit (four sub-tests).
  3. Read back and verify only the targeted byte became 0x00.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cocotb
from pyuvm import uvm_root, UVMError, uvm_sequence

from .base_test       import BaseTest
from vip.obi_seq_item import ObiSeqItem

TEST_ADDR = 0x100


class ByteEnableSeq(uvm_sequence):

    def __init__(self, name, byte_idx: int):
        super().__init__(name)
        self.byte_idx = byte_idx

    async def body(self):
        # Step 1: fill word with all 1s
        item = ObiSeqItem.write(addr=TEST_ADDR, data=0xFFFF_FFFF, be=0xF)
        await self.start_item(item)
        await self.finish_item(item)

        # Step 2: zero out only byte <byte_idx>
        be = 1 << self.byte_idx
        item = ObiSeqItem.write(addr=TEST_ADDR, data=0x0000_0000, be=be)
        await self.start_item(item)
        await self.finish_item(item)

        # Step 3: read back – scoreboard verifies against reference model
        item = ObiSeqItem.read(addr=TEST_ADDR)
        await self.start_item(item)
        await self.finish_item(item)

        # Independent inline check (belt-and-suspenders alongside scoreboard)
        mask    = 0xFF << (self.byte_idx * 8)
        keep    = 0xFFFF_FFFF & ~mask
        expected = keep  # targeted byte=0x00, rest=0xFF
        if item.rdata != expected:
            raise UVMError(
                f"BYTE-EN byte{self.byte_idx}: addr=0x{TEST_ADDR:08x} "
                f"expected=0x{expected:08x} got=0x{item.rdata:08x}"
            )


class TestByteEnable(BaseTest):

    async def main(self):
        for byte_idx in range(4):
            seq = ByteEnableSeq(f"be_seq_b{byte_idx}", byte_idx=byte_idx)
            await seq.start(self.env.agent.seqr)
            self.logger.info(f"BYTE-EN byte{byte_idx}: PASS")

        self.logger.info("BYTE-ENABLE: ALL sub-tests PASSED")


@cocotb.test()
async def test_byte_enable(dut):
    """Byte enable: write with be!=0xF must preserve unmasked bytes."""
    await uvm_root().run_test("TestByteEnable")
