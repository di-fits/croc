# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0

"""OBI bus monitor.

Independently observes A-channel and R-channel signals.  For each completed
transaction (A-channel accepted + R-channel response matched) it writes a
fully-populated ObiSeqItem to the analysis port.

Matching strategy: OBI with IdWidth=1 and a single SRAM port produces
responses in-order, so a simple FIFO queue suffices.  When a cycle has both
a new A-channel accept AND an R-channel response, the R-channel is matched
against the *previous* pending entry (it was already in-flight), then the
new A-channel entry is appended.
"""

import collections
from cocotb.triggers import RisingEdge
from pyuvm import uvm_component, uvm_analysis_port, ConfigDB

from .obi_seq_item import ObiSeqItem


class ObiMonitor(uvm_component):

    def build_phase(self):
        self.dut = ConfigDB().get(self, "", "DUT")
        self.ap  = uvm_analysis_port("ap", self)

    async def run_phase(self):
        dut = self.dut
        # Queue of (addr, we, wdata, be, aid) for in-flight A-channel transfers
        pending: collections.deque = collections.deque()

        while True:
            await RisingEdge(dut.clk_i)

            # --- R-channel sampled first: matches the OLDEST pending request ---
            r_valid = int(dut.obi_rvalid_o.value)
            if r_valid:
                txn = ObiSeqItem("mon_txn")
                if pending:
                    req = pending.popleft()
                    txn.addr  = req["addr"]
                    txn.we    = req["we"]
                    txn.wdata = req["wdata"]
                    txn.be    = req["be"]
                    txn.aid   = req["aid"]
                txn.rdata = int(dut.obi_rdata_o.value)
                txn.rid   = int(dut.obi_rid_o.value)
                txn.err   = int(dut.obi_err_o.value)
                self.ap.write(txn)

            # --- A-channel: record newly accepted transfers ---
            a_req = int(dut.obi_req_i.value)
            a_gnt = int(dut.obi_gnt_o.value)
            if a_req and a_gnt:
                pending.append({
                    "addr":  int(dut.obi_addr_i.value),
                    "we":    int(dut.obi_we_i.value),
                    "wdata": int(dut.obi_wdata_i.value),
                    "be":    int(dut.obi_be_i.value),
                    "aid":   int(dut.obi_aid_i.value),
                })
