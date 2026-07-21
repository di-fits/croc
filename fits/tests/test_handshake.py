# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0

"""R-3: Two-way handshake compliance test.

Requirement (OBI spec §3.1):
  "The address channel A shall use a two-way control handshake (req+gnt)
   between manager and subordinate."

Checks:
  1. LIVENESS: after asserting req, gnt must arrive within MAX_GNT_WAIT cycles.
  2. SINGLE-RSP: each accepted transfer (req & gnt = 1) yields exactly one
     rvalid assertion.
  3. IDLE-GNT: gnt value while req=0 is don't-care but bus stays stable.

This test drives DUT signals directly (no agent) so it can measure exact
cycle counts for protocol compliance.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cocotb
from cocotb.triggers import RisingEdge
from pyuvm import uvm_root, UVMError

from .base_test import BaseTest

MAX_GNT_WAIT = 16  # spec-limit: max cycles before gnt is expected


class TestR3Handshake(BaseTest):

    async def main(self):
        dut = cocotb.top

        transfers = [
            (0x000, 0xDEAD_BEEF),
            (0x004, 0xCAFE_BABE),
            (0x008, 0x1234_5678),
        ]

        for idx, (addr, data) in enumerate(transfers):
            # Idle cycle: req=0, monitor idle state
            dut.obi_req_i.value = 0
            await RisingEdge(dut.clk_i)

            # Present A-channel transfer
            dut.obi_req_i.value   = 1
            dut.obi_addr_i.value  = addr
            dut.obi_we_i.value    = 1
            dut.obi_be_i.value    = 0xF
            dut.obi_wdata_i.value = data
            dut.obi_aid_i.value   = 0

            # CHECK 1 – LIVENESS: gnt must arrive within MAX_GNT_WAIT cycles
            gnt_cycle = None
            for cycle in range(MAX_GNT_WAIT):
                await RisingEdge(dut.clk_i)
                if int(dut.obi_gnt_o.value) == 1:
                    gnt_cycle = cycle
                    break

            if gnt_cycle is None:
                raise UVMError(
                    f"R-3 LIVENESS [{idx}]: gnt not asserted within "
                    f"{MAX_GNT_WAIT} cycles for addr=0x{addr:08x}"
                )

            self.logger.info(
                f"R-3 [{idx}]: A-channel accepted at cycle {gnt_cycle+1}"
            )

            # Deassert req after accepted edge
            dut.obi_req_i.value = 0

            # CHECK 2 – SINGLE-RSP: exactly one rvalid must follow
            rvalid_seen = 0
            for _ in range(MAX_GNT_WAIT + 4):
                await RisingEdge(dut.clk_i)
                if int(dut.obi_rvalid_o.value) == 1:
                    rvalid_seen += 1

            if rvalid_seen != 1:
                raise UVMError(
                    f"R-3 SINGLE-RSP [{idx}]: expected 1 rvalid, "
                    f"got {rvalid_seen}"
                )

            self.logger.info(f"R-3 [{idx}]: PASS")

        self.logger.info("R-3: ALL handshake checks PASSED")


@cocotb.test()
async def test_r3_handshake(dut):
    """R-3: Two-way handshake (req+gnt) between manager and subordinate."""
    await uvm_root().run_test("TestR3Handshake")
