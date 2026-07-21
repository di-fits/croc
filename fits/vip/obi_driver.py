# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0

"""OBI manager-side driver.

Drives the A-channel, waits for gnt, then waits for the R-channel rvalid.
Response fields (rdata, rid, err) are written into the seq_item before
item_done() so the originating sequence can read them back.

Behaviour is derived from the ObiCfg stored in ConfigDB:

  UseRReady=False (default)
    rready is tied to 1 inside the DUT.  The driver does not drive rready
    and accepts every rvalid immediately (response phase = 1 cycle).

  UseRReady=True
    The driver drives rready=1 after obi_rready_i is asserted on the DUT
    wrapper.  Backpressure (rready=0 for N cycles) can be added in a future
    revision by subclassing and overriding _rready_delay().

  Integrity=True
    The driver generates reqpar = ~req on every cycle req is driven.

  CombGnt=True / False
    No difference in driver behaviour — both wait for gnt at a rising edge.
"""

import cocotb
from cocotb.triggers import RisingEdge
from pyuvm import uvm_driver, ConfigDB

from .obi_cfg      import ObiCfg, cfg_from_env
from .obi_seq_item import ObiSeqItem


class ObiDriver(uvm_driver):

    def build_phase(self):
        self.dut = ConfigDB().get(self, "", "DUT")

        try:
            self.cfg: ObiCfg = ConfigDB().get(self, "", "OBI_CFG")
        except Exception:
            self.cfg = cfg_from_env()

    async def run_phase(self):
        dut = self.dut

        # Safe idle state
        dut.obi_req_i.value   = 0
        dut.obi_addr_i.value  = 0
        dut.obi_we_i.value    = 0
        dut.obi_be_i.value    = 0xF
        dut.obi_wdata_i.value = 0
        dut.obi_aid_i.value   = 0

        if self.cfg.UseRReady:
            try:
                dut.obi_rready_i.value = 1   # default: always ready
            except AttributeError:
                pass  # signal absent — DUT ties rready internally

        if self.cfg.Integrity:
            try:
                dut.obi_reqpar_i.value = 1   # ~req when req=0 → reqpar=1
            except AttributeError:
                pass

        await RisingEdge(dut.rst_ni)

        while True:
            item: ObiSeqItem = await self.seq_item_port.get_next_item()
            await self._drive(item)
            self.seq_item_port.item_done()

    async def _drive(self, item: ObiSeqItem):
        dut = self.dut
        cfg = self.cfg

        # ---- A-channel: present transaction --------------------------------
        dut.obi_req_i.value   = 1
        dut.obi_addr_i.value  = item.addr
        dut.obi_we_i.value    = item.we
        dut.obi_be_i.value    = item.be
        dut.obi_wdata_i.value = item.wdata
        dut.obi_aid_i.value   = item.aid

        # R-14: drive reqpar = ~req when Integrity=True
        if cfg.Integrity:
            try:
                dut.obi_reqpar_i.value = 0   # ~1 = 0 while req=1
            except AttributeError:
                pass

        # Wait for gnt (A-channel transfer accepted when req & gnt = 1)
        while True:
            await RisingEdge(dut.clk_i)
            if int(dut.obi_gnt_o.value) == 1:
                break

        # ---- Deassert req -------------------------------------------------
        dut.obi_req_i.value = 0
        if cfg.Integrity:
            try:
                dut.obi_reqpar_i.value = 1   # ~req when req=0
            except AttributeError:
                pass

        # ---- R-channel: wait for rvalid and accept response ---------------
        # UseRReady=False: rready is internally tied to 1; each rvalid is
        #   consumed in the same cycle it asserts (1-cycle response phase).
        # UseRReady=True:  the driver drives rready=1 immediately on every
        #   rvalid (no backpressure by default).  Override _rready_delay() in
        #   a subclass to insert deliberate backpressure for R-4.1.1 testing.
        while True:
            await RisingEdge(dut.clk_i)
            if int(dut.obi_rvalid_o.value) == 1:
                item.rdata = int(dut.obi_rdata_o.value)
                item.rid   = int(dut.obi_rid_o.value)
                item.err   = int(dut.obi_err_o.value)
                # For UseRReady=True, drive rready=1 to accept the response.
                # The response is captured on the cycle we detect rvalid=1.
                if cfg.UseRReady:
                    try:
                        dut.obi_rready_i.value = await self._rready_delay()
                    except AttributeError:
                        pass
                break

    async def _rready_delay(self) -> int:
        """Return the rready value to drive when rvalid is seen.

        Default: 1 (accept immediately).  Override in a subclass to insert
        backpressure for R-4.1.1 / R-27 testing:

            async def _rready_delay(self):
                for _ in range(N):
                    dut.obi_rready_i.value = 0
                    await RisingEdge(self.dut.clk_i)
                return 1
        """
        return 1
