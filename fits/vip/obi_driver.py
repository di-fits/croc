"""OBI manager-side driver.

Drives the A-channel, waits for gnt, then waits for the R-channel rvalid.
Response fields (rdata, rid, err) are written into the seq_item before
item_done() so the originating sequence can read them back.

Protocol (UseRReady=0, CombGnt=0):
  1. Assert req with stable addr/we/be/wdata/aid.
  2. On every rising clock edge sample gnt; transaction accepted when
     req=1 AND gnt=1 at the same edge.
  3. Deassert req after the accepted edge (manager is free to pipeline,
     but we keep it simple: one in-flight at a time).
  4. Wait for rvalid=1; sample rdata/rid/err.
"""

import cocotb
from cocotb.triggers import RisingEdge
from pyuvm import uvm_driver, ConfigDB

from .obi_seq_item import ObiSeqItem


class ObiDriver(uvm_driver):

    def build_phase(self):
        self.dut = ConfigDB().get(self, "", "DUT")

    async def run_phase(self):
        dut = self.dut
        # Safe idle state
        dut.obi_req_i.value   = 0
        dut.obi_addr_i.value  = 0
        dut.obi_we_i.value    = 0
        dut.obi_be_i.value    = 0xF
        dut.obi_wdata_i.value = 0
        dut.obi_aid_i.value   = 0

        # Wait until reset is released
        await RisingEdge(dut.rst_ni)

        while True:
            item: ObiSeqItem = await self.seq_item_port.get_next_item()
            await self._drive(item)
            self.seq_item_port.item_done()

    async def _drive(self, item: ObiSeqItem):
        dut = self.dut

        # ---- A-channel: present transaction --------------------------------
        dut.obi_req_i.value   = 1
        dut.obi_addr_i.value  = item.addr
        dut.obi_we_i.value    = item.we
        dut.obi_be_i.value    = item.be
        dut.obi_wdata_i.value = item.wdata
        dut.obi_aid_i.value   = item.aid

        # Wait for gnt (spec: A-channel transfer completes when req & gnt = 1)
        while True:
            await RisingEdge(dut.clk_i)
            if int(dut.obi_gnt_o.value) == 1:
                break  # transaction accepted this edge

        # ---- Deassert req -------------------------------------------------
        dut.obi_req_i.value = 0

        # ---- R-channel: wait for rvalid -----------------------------------
        # spec: subordinate must produce exactly one rvalid per accepted transfer
        while True:
            await RisingEdge(dut.clk_i)
            if int(dut.obi_rvalid_o.value) == 1:
                item.rdata = int(dut.obi_rdata_o.value)
                item.rid   = int(dut.obi_rid_o.value)
                item.err   = int(dut.obi_err_o.value)
                break
