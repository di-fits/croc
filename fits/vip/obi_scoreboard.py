# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0

"""OBI scoreboard — reference memory model and compliance checker.

Receives completed ObiSeqItem transactions from the monitor's analysis port
via a uvm_tlm_analysis_fifo.

Checks performed:
  - FUNC-WR/RD: read data matches previously written data (reference model,
                byte-enable aware).
  - ERR-NEVER:  err must always be 0 (SRAM subordinate never faults).
  - RID-MATCH:  rid in the response must equal aid of the accepted request.
"""

from pyuvm import (
    uvm_component,
    uvm_tlm_analysis_fifo,
    UVMError,
)

from .obi_seq_item import ObiSeqItem


class ObiScoreboard(uvm_component):

    def build_phase(self):
        # Reference memory: word_addr (int) → 32-bit value
        self._mem: dict[int, int] = {}
        self._fifo = uvm_tlm_analysis_fifo("fifo", self)
        # Expose the fifo's analysis_export so the env can connect the
        # monitor's analysis port to us directly:
        #   env.agent.monitor.ap.connect(env.scoreboard.analysis_export)
        self.analysis_export = self._fifo.analysis_export

    async def run_phase(self):
        while True:
            txn: ObiSeqItem = await self._fifo.get()
            self._check(txn)

    # ------------------------------------------------------------------
    def _check(self, txn: ObiSeqItem):

        # CHECK: err must be 0 for behavioural SRAM
        if txn.err != 0:
            self.logger.error(f"ERR-NEVER violation: err=1 on {txn}")
            raise UVMError("ERR-NEVER")

        # CHECK: rid must equal aid (in-order, single-ID config)
        if txn.rid != txn.aid:
            self.logger.error(
                f"RID-MATCH violation: aid={txn.aid} but rid={txn.rid} | {txn}"
            )
            raise UVMError("RID-MATCH")

        word_addr = txn.addr >> 2

        if txn.we:
            # UPDATE reference model applying byte enables
            old = self._mem.get(word_addr, 0)
            new = old
            for byte_idx in range(4):
                if txn.be & (1 << byte_idx):
                    shift    = byte_idx * 8
                    byte_val = (txn.wdata >> shift) & 0xFF
                    new      = (new & ~(0xFF << shift)) | (byte_val << shift)
            self._mem[word_addr] = new
        else:
            # CHECK read data against reference model
            expected = self._mem.get(word_addr, 0)
            if txn.rdata != expected:
                self.logger.error(
                    f"FUNC-RD violation: addr=0x{txn.addr:08x} "
                    f"expected=0x{expected:08x} got=0x{txn.rdata:08x}"
                )
                raise UVMError("FUNC-RD")
