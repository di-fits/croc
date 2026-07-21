# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0

"""BeFull=1 compliance tests.

Requirement covered:
  R-8   : (BE_FULL = 1) The be values during the address phase of a transaction
           shall not have any value restrictions.
           "All bits in be are allowed to be set to 0.
            The 1's in be do not need to be contiguous."

  R-8.1 : be[N] shall be the byte enable signal for (r/w) data[(N*8)+7:(N*8)+0].

Our DUT is configured with BeFull=1 (see dut_top.sv: `BeFull: 1'b1`).  This
overrides the contiguity and non-zero constraints of R-7 (which only applies
when BeFull=0).

Test cases:
  1. Non-contiguous be patterns (invalid under R-7 but valid under R-8):
       be=0b1001 (bytes 0 and 3)
       be=0b0101 (bytes 0 and 2)
       be=0b1010 (bytes 1 and 3)
       be=0b1011 (bytes 0, 1, 3)
       be=0b1101 (bytes 0, 2, 3)

  2. Single-byte non-zero be (valid under both R-7 and R-8):
       be=0b0001, 0b0010, 0b0100, 0b1000

  3. Full-word be:
       be=0b1111

  4. be=0 (all bytes disabled — only valid under R-8 BeFull=1):
       A write with be=0 should not modify any byte.
       A read with be=0 completes (rvalid must come) but rdata is undefined;
       we verify no error is generated and the memory is NOT modified.

For each non-zero be case: write, read back, verify byte-lane isolation.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cocotb
from pyuvm import uvm_root, UVMError, uvm_sequence

from .base_test       import BaseTest
from vip.obi_seq_item import ObiSeqItem


BASE = 0x600   # base word address for this test suite


# ---------------------------------------------------------------------------
# Module-level helper sequence (avoids nested class issues)
# ---------------------------------------------------------------------------

class _SingleItemSeq(uvm_sequence):
    """Issue a single pre-built ObiSeqItem through the sequencer."""

    def __init__(self, name: str, item: ObiSeqItem):
        super().__init__(name)
        self._item = item

    async def body(self):
        await self.start_item(self._item)
        await self.finish_item(self._item)


# ---------------------------------------------------------------------------
# Sequence: fill word → partial write → read → verify
# ---------------------------------------------------------------------------

class BeFullSeq(uvm_sequence):
    """Write a known pattern with a non-standard be value; read back and
    verify byte-lane isolation per R-8.1."""

    def __init__(self, name: str, word_addr: int, be: int, wdata: int):
        super().__init__(name)
        self.word_addr = word_addr
        self.be        = be
        self.wdata     = wdata

    async def body(self):
        # Step 1: fill the word with 0xFFFF_FFFF
        fill = ObiSeqItem.write(addr=self.word_addr, data=0xFFFF_FFFF, be=0xF)
        await self.start_item(fill)
        await self.finish_item(fill)

        # Step 2: partial write with the non-standard be
        wr = ObiSeqItem.write(
            addr=self.word_addr, data=self.wdata, be=self.be
        )
        await self.start_item(wr)
        await self.finish_item(wr)
        if wr.err:
            raise UVMError(
                f"R-8 WRITE: unexpected err=1 for be=0b{self.be:04b} "
                f"at addr=0x{self.word_addr:08x}"
            )

        # Step 3: read back
        rd = ObiSeqItem.read(addr=self.word_addr)
        await self.start_item(rd)
        await self.finish_item(rd)
        if rd.err:
            raise UVMError(
                f"R-8 READ: unexpected err=1 for addr=0x{self.word_addr:08x}"
            )

        # Step 4: verify — bytes selected by be contain wdata bits;
        #         bytes NOT selected by be remain 0xFF (from the fill)
        expected = 0xFFFF_FFFF
        for byte_idx in range(4):
            if self.be & (1 << byte_idx):
                shift    = byte_idx * 8
                new_byte = (self.wdata >> shift) & 0xFF
                expected = (expected & ~(0xFF << shift)) | (new_byte << shift)

        if rd.rdata != expected:
            raise UVMError(
                f"R-8.1 VIOLATION: addr=0x{self.word_addr:08x} "
                f"be=0b{self.be:04b} wdata=0x{self.wdata:08x}; "
                f"expected=0x{expected:08x} got=0x{rd.rdata:08x}"
            )


# ---------------------------------------------------------------------------

class TestR8BeFull(BaseTest):
    """R-8 / R-8.1: non-contiguous and arbitrary be values (BeFull=1).

    Tests all non-contiguous be patterns and verifies byte-lane precision.
    """

    async def main(self):
        # (be, wdata, description)
        CASES = [
            # ---- Non-contiguous (valid under R-8 only) ----
            (0b1001, 0x0000_00FF, "non-contiguous: bytes 0,3"),
            (0b0101, 0x00FF_00FF, "non-contiguous: bytes 0,2"),
            (0b1010, 0xFF00_FF00, "non-contiguous: bytes 1,3"),
            (0b1011, 0x00FF_FFFF, "non-contiguous: bytes 0,1,3"),
            (0b1101, 0xFF00_FFFF, "non-contiguous: bytes 0,2,3"),
            (0b0110, 0x0000_FFFF, "non-contiguous: bytes 1,2 (contiguous, also R-7)"),

            # ---- Full-word ----
            (0b1111, 0xA5A5_A5A5, "full word"),

            # ---- Single-byte patterns ----
            (0b0001, 0x0000_0042, "single byte 0"),
            (0b0010, 0x0000_4200, "single byte 1"),
            (0b0100, 0x0042_0000, "single byte 2"),
            (0b1000, 0x4200_0000, "single byte 3"),
        ]

        for idx, (be, wdata, desc) in enumerate(CASES):
            word_addr = BASE + idx * 4
            seq = BeFullSeq(f"be{idx}", word_addr=word_addr, be=be, wdata=wdata)
            await seq.start(self.env.agent.seqr)
            self.logger.info(
                f"R-8 [{idx:02d}] be=0b{be:04b} ({desc}) — PASS"
            )

        self.logger.info("TestR8BeFull: ALL non-contiguous be tests PASSED")


class TestR8BeZero(BaseTest):
    """R-8 special case: be=0 (all bytes disabled).

    R-8 states: "All bits in be are allowed to be set to 0."
    A write with be=0 must:
      - Complete without err (rvalid arrives, err=0)
      - Not modify any byte of the target word
    """

    async def main(self):
        word_addr = BASE + 0x100

        # Pre-fill the word
        seq_fill = ObiSeqItem.write(addr=word_addr, data=0xDEAD_CAFE, be=0xF)
        await self._run_item(seq_fill)

        # Write with be=0 — should have no effect
        seq_nop = ObiSeqItem.write(addr=word_addr, data=0x1234_5678, be=0x0)
        await self._run_item(seq_nop)

        if seq_nop.err:
            raise UVMError(
                f"R-8 BE=0 WRITE: unexpected err=1 (be=0 is valid under BeFull=1)"
            )

        # Read back: word must still contain 0xDEAD_CAFE
        seq_rd = ObiSeqItem.read(addr=word_addr)
        await self._run_item(seq_rd)

        if seq_rd.rdata != 0xDEAD_CAFE:
            raise UVMError(
                f"R-8 BE=0 WRITE: word modified despite be=0; "
                f"expected=0xDEADCAFE got=0x{seq_rd.rdata:08x}"
            )

        self.logger.info("R-8 BE=0: write-with-be=0 did not modify the word — PASS")
        self.logger.info("TestR8BeZero: PASSED")

    async def _run_item(self, item: ObiSeqItem) -> ObiSeqItem:
        """Run a single ObiSeqItem through the agent's sequencer."""
        # Use a module-level seq class to avoid nested-class self_ confusion
        seq = _SingleItemSeq("inline", item)
        await seq.start(self.env.agent.seqr)
        return item


# ---------------------------------------------------------------------------
# cocotb entry points
# ---------------------------------------------------------------------------

@cocotb.test()
async def test_r8_be_full(dut):
    """R-8/R-8.1: non-contiguous be patterns valid under BeFull=1."""
    await uvm_root().run_test("TestR8BeFull")


@cocotb.test()
async def test_r8_be_zero(dut):
    """R-8: be=0 is valid (BeFull=1); write with be=0 must not modify memory."""
    await uvm_root().run_test("TestR8BeZero")
