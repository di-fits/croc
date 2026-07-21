# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0

"""Address-alignment compliance tests.

Requirement covered:
  R-9 : The least significant addr bits shall be consistent with the be value
        during the address phase of a transaction:
          "If i is the index of the least significant bit in be that is 1,
           then the least significant addr bits shall be <= i."

        For DATA_WIDTH=32 (be = 4 bits, addr[1:0] relevant):
          be=4'b0001 → LSB of be is bit 0 → addr[1:0] <= 0  (word-aligned)
          be=4'b0010 → LSB of be is bit 1 → addr[1:0] <= 1
          be=4'b0100 → LSB of be is bit 2 → addr[1:0] <= 2
          be=4'b1000 → LSB of be is bit 3 → addr[1:0] <= 3  (any alignment)
          be=4'b0011 → LSB of be is bit 0 → addr[1:0] <= 0
          be=4'b0110 → LSB of be is bit 1 → addr[1:0] <= 1
          be=4'b1100 → LSB of be is bit 2 → addr[1:0] <= 2
          be=4'b1111 → LSB of be is bit 0 → addr[1:0] <= 0

DUT has BeFull=1 so R-8 applies (no be value restrictions), but R-9 addr-be
consistency still applies.

Test strategy:
  For each (addr, be) pair in the valid matrix:
    1. Write a unique pattern to the word.
    2. Read back using the same addr and be.
    3. Verify only the addressed byte lanes contain expected data.
    4. Verify the manager (our driver) correctly follows R-9 addr-be pairing.

The ObiProtocolChecker does NOT currently check R-9 (addr-be consistency is
a manager-side requirement; the spec says subordinate behaviour is
"unpredictable" for invalid addr-be, not an error). These tests validate that
our driver issues correctly-aligned transactions and that the SRAM responds
correctly to them.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cocotb
from pyuvm import uvm_root, UVMError, uvm_sequence

from .base_test       import BaseTest
from vip.obi_seq_item import ObiSeqItem

MAX_WAIT = 16

# Base address for all alignment tests (256-byte aligned, safely in SRAM range)
BASE = 0x100


# ---------------------------------------------------------------------------
# Helper to verify R-9 consistency for a given (addr, be)
# ---------------------------------------------------------------------------

def _lsb_of_be(be: int) -> int:
    """Return the index of the least-significant set bit in be."""
    for i in range(8):
        if be & (1 << i):
            return i
    return -1   # be=0: no constraint per R-9 (no set bits)


def _check_r9(addr: int, be: int) -> None:
    """Assert addr[1:0] <= lsb_of_be(be) per R-9 (DATA_WIDTH=32 → 2 LSBs)."""
    lsb = _lsb_of_be(be)
    if lsb < 0:
        return   # be=0 (BeFull=1 allows it; R-9 constraint not applicable)
    addr_lsbs = addr & 0x3
    if addr_lsbs > lsb:
        raise UVMError(
            f"R-9 VIOLATION in test stimulus: addr=0x{addr:08x} "
            f"addr[1:0]={addr_lsbs} but lsb(be=0b{be:04b})={lsb}; "
            f"requires addr[1:0] <= {lsb}"
        )


# ---------------------------------------------------------------------------
# Sequence for one alignment test case
# ---------------------------------------------------------------------------

class AlignSeq(uvm_sequence):
    """Write a full word then read back using a specific addr/be pair."""

    def __init__(self, name: str, word_base: int, byte_offset: int, be: int):
        super().__init__(name)
        # word_base: word-aligned base address (addr[1:0] == 0)
        # byte_offset: offset within the word (0-3), gives addr[1:0]
        # be: byte-enable mask
        self.addr     = word_base + byte_offset
        self.be       = be
        self.word_base = word_base
        self.byte_offset = byte_offset

    async def body(self):
        # Validate that the test stimulus itself is R-9 compliant
        _check_r9(self.addr, self.be)

        # Step 1: fill the word with a known pattern
        fill_item = ObiSeqItem.write(addr=self.word_base, data=0xFFFF_FFFF, be=0xF)
        await self.start_item(fill_item)
        await self.finish_item(fill_item)

        # Step 2: write zeros only to the targeted byte lanes
        zero_item = ObiSeqItem.write(addr=self.addr, data=0x0000_0000, be=self.be)
        await self.start_item(zero_item)
        await self.finish_item(zero_item)

        # Step 3: read back the full word and check byte-lane isolation
        read_item = ObiSeqItem.read(addr=self.word_base)
        await self.start_item(read_item)
        await self.finish_item(read_item)

        # Build expected value: be-targeted lanes are 0x00, others are 0xFF
        expected = 0xFFFF_FFFF
        for byte_idx in range(4):
            if self.be & (1 << byte_idx):
                expected &= ~(0xFF << (byte_idx * 8))

        if read_item.rdata != expected:
            raise UVMError(
                f"R-9 FUNC: addr=0x{self.addr:08x} be=0b{self.be:04b} "
                f"expected=0x{expected:08x} got=0x{read_item.rdata:08x}"
            )


# ---------------------------------------------------------------------------

class TestR9AddrAlign(BaseTest):
    """R-9: systematic addr-be consistency test matrix.

    Tests all combinations of:
      - Single-byte accesses (be has one set bit, addr[1:0] = lsb(be))
      - Multi-byte (halfword) accesses (be contiguous 2 bits)
      - Full-word access (be=0xF, addr word-aligned)
      - Misaligned-but-valid accesses (e.g. addr=0x101, be=0b0010)
    """

    async def main(self):
        # Each entry: (byte_offset, be, description)
        # byte_offset is added to a word-aligned base; addr[1:0] = byte_offset
        MATRIX = [
            # Single-byte accesses — be[i]=1 only, addr[1:0] <= i
            (0, 0b0001, "byte0: addr[1:0]=0, be=0001"),
            (1, 0b0010, "byte1: addr[1:0]=1, be=0010"),
            (2, 0b0100, "byte2: addr[1:0]=2, be=0100"),
            (3, 0b1000, "byte3: addr[1:0]=3, be=1000"),

            # Halfword accesses (contiguous 2 bits)
            (0, 0b0011, "hw0-1: addr[1:0]=0, be=0011"),
            (1, 0b0110, "hw1-2: addr[1:0]=1, be=0110"),
            (2, 0b1100, "hw2-3: addr[1:0]=2, be=1100"),

            # 3-byte accesses
            (0, 0b0111, "3b0-2: addr[1:0]=0, be=0111"),
            (1, 0b1110, "3b1-3: addr[1:0]=1, be=1110"),

            # Full-word access
            (0, 0b1111, "word:  addr[1:0]=0, be=1111"),

            # addr[1:0] < lsb(be) also valid (less restrictive address)
            (0, 0b0010, "under-align: addr[1:0]=0 < lsb(be)=1, be=0010"),
            (0, 0b1000, "under-align: addr[1:0]=0 < lsb(be)=3, be=1000"),
        ]

        for idx, (offset, be, desc) in enumerate(MATRIX):
            # Use a different word address per case to avoid cross-contamination
            word_base = BASE + idx * 4

            seq = AlignSeq(
                name=f"align_{idx}",
                word_base=word_base,
                byte_offset=offset,
                be=be,
            )
            await seq.start(self.env.agent.seqr)
            self.logger.info(f"R-9 [{idx:02d}] {desc} — PASS")

        self.logger.info("TestR9AddrAlign: ALL alignment checks PASSED")


# ---------------------------------------------------------------------------
# cocotb entry point
# ---------------------------------------------------------------------------

@cocotb.test()
async def test_r9_addr_align(dut):
    """R-9: addr[1:0] <= lsb(be) — systematic addr/be consistency matrix."""
    await uvm_root().run_test("TestR9AddrAlign")
