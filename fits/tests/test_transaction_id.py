# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0

"""Transaction identifier compliance tests.

Requirement covered:
  R-10 : For each OBI transaction an OBI subordinate shall 'mirror back' the
         value received on aid via rid (i.e. the rid for the response phase
         transfer shall be equal to the aid of the corresponding address phase
         transfer).

DUT configuration: IdWidth=1 → aid and rid are 1-bit (valid values: 0 and 1).

The ObiScoreboard already checks rid==aid for every transaction observed by
the monitor.  The ObiProtocolChecker also checks R-10 on every rising edge.
These tests add *dedicated*, *explicit* R-10 verification with precise error
messages and systematic coverage of both valid aid values.

Test structure:
  TestR10RidMirroring  — one transaction per aid value (0 and 1), both reads
                          and writes, verify rid==aid in each response
  TestR10AltAid        — alternating aid values across multiple transactions
                          to confirm the DUT never confuses the two
  TestR10AllCombinations — exhaustive: all (we, aid) combinations
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cocotb
from pyuvm import uvm_root, UVMError, uvm_sequence

from .base_test       import BaseTest
from vip.obi_seq_item import ObiSeqItem


# ---------------------------------------------------------------------------
# Shared sequence building block
# ---------------------------------------------------------------------------

class SingleTxnSeq(uvm_sequence):
    """Issue a single transaction and return the response fields."""

    def __init__(self, name: str, addr: int, we: int, data: int = 0, aid: int = 0):
        super().__init__(name)
        self.addr = addr
        self.we   = we
        self.data = data
        self.aid  = aid
        # Filled after finish_item
        self.rdata: int = 0
        self.rid:   int = 0
        self.err:   int = 0

    async def body(self):
        if self.we:
            item = ObiSeqItem.write(addr=self.addr, data=self.data, aid=self.aid)
        else:
            item = ObiSeqItem.read(addr=self.addr, aid=self.aid)
        await self.start_item(item)
        await self.finish_item(item)
        self.rdata = item.rdata
        self.rid   = item.rid
        self.err   = item.err


# ---------------------------------------------------------------------------

class TestR10RidMirroring(BaseTest):
    """R-10: rid must mirror aid for every transaction.

    Matrix:
      (we=1, aid=0), (we=1, aid=1)  — write transactions
      (we=0, aid=0), (we=0, aid=1)  — read transactions
    """

    async def main(self):
        BASE = 0x300

        CASES = [
            (BASE + 0x00, 1, 0xDEAD_0001, 0, "write  aid=0"),
            (BASE + 0x04, 1, 0xDEAD_0002, 1, "write  aid=1"),
            (BASE + 0x00, 0, 0,           0, "read   aid=0"),
            (BASE + 0x04, 0, 0,           1, "read   aid=1"),
        ]

        for idx, (addr, we, data, aid, desc) in enumerate(CASES):
            seq = SingleTxnSeq(f"s{idx}", addr=addr, we=we, data=data, aid=aid)
            await seq.start(self.env.agent.seqr)

            if seq.rid != aid:
                raise UVMError(
                    f"R-10 [{idx}] {desc}: aid={aid} but rid={seq.rid}; "
                    f"subordinate must mirror aid unchanged via rid"
                )

            self.logger.info(f"R-10 [{idx}] {desc}: aid={aid} rid={seq.rid} — PASS")

        self.logger.info("TestR10RidMirroring: ALL checks PASSED")


class TestR10AltAid(BaseTest):
    """R-10: alternating aid values — verify the DUT never confuses them.

    Sequence: 0,1,0,1,0,1,0,1 aid values across 8 write transactions,
    then 0,1,0,1,0,1,0,1 across 8 read transactions.
    """

    N = 8
    BASE = 0x400

    async def main(self):
        # --- Writes with alternating aid ---
        for i in range(self.N):
            aid  = i % 2
            addr = self.BASE + i * 4
            seq  = SingleTxnSeq(f"w{i}", addr=addr, we=1,
                                data=0xA000_0000 | i, aid=aid)
            await seq.start(self.env.agent.seqr)
            if seq.rid != aid:
                raise UVMError(
                    f"R-10 ALT WRITE [{i}]: aid={aid} but rid={seq.rid}"
                )

        self.logger.info("R-10 ALT: all write rid checks PASSED")

        # --- Reads with alternating aid ---
        for i in range(self.N):
            aid  = i % 2
            addr = self.BASE + i * 4
            seq  = SingleTxnSeq(f"r{i}", addr=addr, we=0, aid=aid)
            await seq.start(self.env.agent.seqr)
            if seq.rid != aid:
                raise UVMError(
                    f"R-10 ALT READ [{i}]: aid={aid} but rid={seq.rid}"
                )
            # rdata is not checked: R-10 requires rid==aid only.
            # rdata content is DUT-specific (memory echo vs. register value).

        self.logger.info("R-10 ALT: all read rid checks PASSED")
        self.logger.info("TestR10AltAid: ALL checks PASSED")


class TestR10AllCombinations(BaseTest):
    """R-10 exhaustive: (we ∈ {0,1}) × (aid ∈ {0,1}) — 4 combinations."""

    BASE = 0x500

    async def main(self):
        COMBOS = [
            (0, 0, "we=0 aid=0"),
            (0, 1, "we=0 aid=1"),
            (1, 0, "we=1 aid=0"),
            (1, 1, "we=1 aid=1"),
        ]

        # Pre-write known data for reads
        for idx, (we, aid, _) in enumerate(COMBOS):
            if we == 0:
                seq = SingleTxnSeq(f"pre{idx}", addr=self.BASE + idx * 4,
                                   we=1, data=0xC000_0000 | idx, aid=0)
                await seq.start(self.env.agent.seqr)

        for idx, (we, aid, desc) in enumerate(COMBOS):
            addr = self.BASE + idx * 4
            seq  = SingleTxnSeq(f"c{idx}", addr=addr, we=we,
                                data=0xD000_0000 | idx, aid=aid)
            await seq.start(self.env.agent.seqr)

            if seq.rid != aid:
                raise UVMError(
                    f"R-10 COMBO [{idx}] {desc}: aid={aid} rid={seq.rid} mismatch"
                )
            # err is not checked: R-10 requires rid==aid only.
            # A DUT may legitimately return err=1 for unmapped addresses.
            self.logger.info(f"R-10 COMBO [{idx}] {desc}: rid={seq.rid} err={seq.err} — PASS")

        self.logger.info("TestR10AllCombinations: ALL checks PASSED")


# ---------------------------------------------------------------------------
# cocotb entry points
# ---------------------------------------------------------------------------

@cocotb.test()
async def test_r10_rid_mirroring(dut):
    """R-10: rid shall mirror aid for every transaction."""
    await uvm_root().run_test("TestR10RidMirroring")


@cocotb.test()
async def test_r10_alt_aid(dut):
    """R-10: alternating aid=0/1 across multiple transactions."""
    await uvm_root().run_test("TestR10AltAid")


@cocotb.test()
async def test_r10_all_combinations(dut):
    """R-10: exhaustive (we,aid) combination check."""
    await uvm_root().run_test("TestR10AllCombinations")
