# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0

"""Signal dependency compliance tests.

Requirements covered:
  R-21.3 : "For a subordinate, rvalid shall not combinatorially depend on req
             or rready (nor on reqpar or rreadypar)."

  R-22   : "(COMB_GNT == False) gnt (and gntpar) shall not combinatorially
             depend on OBI link inputs."
             Our DUT has CombGnt=False.

Test method — combinatorial dependency check using sub-clock timing:

  In cocotb, driving a DUT signal and then issuing `await Timer(1, "step")`
  causes the simulator to re-evaluate all combinatorial logic without advancing
  the clock.  If an output changes in response to the input change *within the
  same time step*, it has a combinatorial dependency.

  The tests below:
    1. Establish a known bus idle state.
    2. Drive req=1 between clock edges (Timer(1, "step")).
    3. Immediately read rvalid and gnt.
    4. Assert neither rvalid nor gnt changed due to the req assertion.

  For R-21.3: rvalid must not change when req changes mid-cycle.
  For R-22:   gnt must not change when req changes mid-cycle
              (COMB_GNT = False constraint).

DUT specifics:
  - rvalid is registered output of obi_sram_shim → no combinatorial path
    from req to rvalid (R-21.3 trivially satisfied, test confirms it).
  - gnt = sram_gnt = 1'b1 (constant assignment) → independent of req
    (R-22 trivially satisfied; test confirms the constant-gnt invariant).

Note on simulator behaviour:
  Timer(1, "step") triggers a delta-cycle evaluation in event-driven sims.
  In Verilator (cycle-accurate), it advances one time step so any
  immediately-evaluated combinatorial outputs will reflect the new input.
  A registered output will not change until the next rising clock edge.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cocotb
from cocotb.clock    import Clock
from cocotb.triggers import RisingEdge, FallingEdge, Timer
from pyuvm import uvm_root, uvm_test, ConfigDB, UVMError


class TestR213NoCombRvalid(uvm_test):
    """R-21.3: rvalid shall not combinatorially depend on req.

    Protocol:
      1. Start with a stable idle bus (req=0, rvalid should be 0).
      2. Drive req=1 between clock edges.
      3. Issue Timer(1, "step") to allow combinatorial logic to settle.
      4. Read rvalid — must still be 0 (no combinatorial path req → rvalid).
      5. Advance to the next rising edge: rvalid still 0 because no prior
         accepted transaction is pending.
    """

    def build_phase(self):
        ConfigDB().set(None, "*", "DUT", cocotb.top)

    async def run_phase(self):
        dut = cocotb.top
        self.raise_objection()

        cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())

        # Reset sequence
        dut.rst_ni.value    = 0
        dut.obi_req_i.value = 0
        dut.obi_we_i.value  = 0
        dut.obi_be_i.value  = 0xF
        dut.obi_wdata_i.value = 0
        dut.obi_addr_i.value  = 0
        dut.obi_aid_i.value   = 0
        await Timer(50, unit="ns")
        dut.rst_ni.value = 1

        # Let bus settle for a few idle cycles
        for _ in range(5):
            await RisingEdge(dut.clk_i)

        # Capture baseline rvalid (should be 0 — idle bus, no outstanding txn)
        rvalid_before = int(dut.obi_rvalid_o.value)
        if rvalid_before != 0:
            raise UVMError(
                "R-21.3 PRE: rvalid=1 on idle bus (unexpected prior to req assertion)"
            )

        # Wait for the falling edge so we are mid-cycle (away from clock edges)
        await FallingEdge(dut.clk_i)

        # Drive req=1 without a clock edge
        dut.obi_req_i.value = 1

        # One simulation step — combinatorial logic settles
        await Timer(1, unit="step")

        rvalid_after = int(dut.obi_rvalid_o.value)

        # R-21.3: rvalid must not have changed due to the req assertion
        if rvalid_after != rvalid_before:
            raise UVMError(
                f"R-21.3 VIOLATION: rvalid changed from {rvalid_before} to "
                f"{rvalid_after} in the same time step as req was asserted — "
                f"rvalid combinatorially depends on req"
            )

        self.logger.info(
            f"R-21.3: rvalid={rvalid_after} (unchanged) after req assertion "
            f"between clock edges — no combinatorial dependency confirmed"
        )

        # Deassert req and let things settle
        dut.obi_req_i.value = 0

        # Advance to next clock edge and confirm rvalid still 0 (no txn)
        await RisingEdge(dut.clk_i)
        rvalid_next = int(dut.obi_rvalid_o.value)
        if rvalid_next != 0:
            raise UVMError(
                f"R-21.3 POST: rvalid={rvalid_next} one cycle after spurious req "
                f"(req was deasserted before gnt, so no response expected)"
            )

        self.logger.info("R-21.3: rvalid=0 after spurious (non-granted) req — PASS")
        self.logger.info("TestR213NoCombRvalid: PASSED")

        self.drop_objection()


class TestR22NoCombGnt(uvm_test):
    """R-22 (COMB_GNT=False): gnt shall not combinatorially depend on OBI inputs.

    Our DUT drives gnt = sram_gnt = 1'b1 (constant), which is the strongest
    possible form of non-combinatorial gnt: it never depends on any input.

    Test:
      1. Idle bus (req=0).  Record gnt_idle.
      2. Drive req=1 mid-cycle (between clock edges).
      3. Timer(1, "step") to allow combinatorial propagation.
      4. Read gnt — must equal gnt_idle (no combinatorial dependency on req).
      5. Also verify gnt remains constant (=1) across req transitions.
    """

    def build_phase(self):
        ConfigDB().set(None, "*", "DUT", cocotb.top)

    async def run_phase(self):
        dut = cocotb.top
        self.raise_objection()

        cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())

        # Reset
        dut.rst_ni.value    = 0
        dut.obi_req_i.value = 0
        dut.obi_we_i.value  = 0
        dut.obi_be_i.value  = 0xF
        dut.obi_wdata_i.value = 0
        dut.obi_addr_i.value  = 0
        dut.obi_aid_i.value   = 0
        await Timer(50, unit="ns")
        dut.rst_ni.value = 1

        for _ in range(3):
            await RisingEdge(dut.clk_i)

        # Record gnt at idle (req=0)
        await RisingEdge(dut.clk_i)
        gnt_idle = int(dut.obi_gnt_o.value)
        self.logger.info(f"R-22: gnt_idle={gnt_idle} (req=0 baseline)")

        # Mid-cycle: assert req without clock edge
        await FallingEdge(dut.clk_i)
        dut.obi_req_i.value = 1
        await Timer(1, unit="step")

        gnt_after_req = int(dut.obi_gnt_o.value)

        # R-22: gnt must not have changed combinatorially
        if gnt_after_req != gnt_idle:
            raise UVMError(
                f"R-22 VIOLATION: gnt changed from {gnt_idle} to {gnt_after_req} "
                f"in the same time step as req was asserted — "
                f"gnt combinatorially depends on req (COMB_GNT must be False)"
            )

        self.logger.info(
            f"R-22: gnt={gnt_after_req} (unchanged) after req mid-cycle assertion — "
            f"no combinatorial dependency confirmed"
        )

        # Verify gnt remains stable across a full clock cycle with req=1
        await RisingEdge(dut.clk_i)
        gnt_clk = int(dut.obi_gnt_o.value)
        self.logger.info(
            f"R-22: gnt={gnt_clk} at rising edge with req=1 "
            f"({'stable' if gnt_clk == gnt_idle else 'changed — registered update is ok'})"
        )
        # Note: gnt changing at a clock edge is fine (registered update, not combinatorial)

        # Deassert req, verify gnt stays constant (for our constant-gnt DUT)
        dut.obi_req_i.value = 0
        await RisingEdge(dut.clk_i)
        gnt_deasserted = int(dut.obi_gnt_o.value)

        # Our DUT has gnt=1 always; verify it never went to 0
        if gnt_idle != 1:
            raise UVMError(
                f"R-22 DUT CONFIG: expected gnt=1 (constant) on idle bus "
                f"but got gnt_idle={gnt_idle}"
            )
        if gnt_deasserted != 1:
            raise UVMError(
                f"R-22 DUT CONFIG: expected gnt=1 after req de-assert but "
                f"got gnt={gnt_deasserted}"
            )

        self.logger.info(
            f"R-22: gnt constant=1 throughout; no combinatorial path confirmed"
        )
        self.logger.info("TestR22NoCombGnt: PASSED")

        self.drop_objection()


class TestR213MultiReqToggle(uvm_test):
    """R-21.3 extended: rvalid must not track req across multiple toggles.

    Toggles req several times without granting any transaction (impossible
    since our DUT always grants, but we can test with a write+read pattern
    where rvalid comes exactly 1 cycle after gnt, not in the same cycle).

    This test issues N back-to-back transactions and verifies that on EVERY
    accepted cycle (req&gnt=1) rvalid is 0 — ruling out any cycle where
    rvalid might combinatorially reflect the CURRENT req.
    """

    def build_phase(self):
        ConfigDB().set(None, "*", "DUT", cocotb.top)

    async def run_phase(self):
        dut = cocotb.top
        self.raise_objection()

        cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())

        # Reset
        dut.rst_ni.value    = 0
        dut.obi_req_i.value = 0
        dut.obi_we_i.value  = 0
        dut.obi_be_i.value  = 0xF
        dut.obi_wdata_i.value = 0
        dut.obi_addr_i.value  = 0
        dut.obi_aid_i.value   = 0
        await Timer(50, unit="ns")
        dut.rst_ni.value = 1
        await RisingEdge(dut.clk_i)

        # Issue N transactions, each time checking R-21.3 at the accepted cycle
        N = 8
        for i in range(N):
            addr = i * 4
            dut.obi_req_i.value   = 1
            dut.obi_addr_i.value  = addr
            dut.obi_we_i.value    = 1
            dut.obi_be_i.value    = 0xF
            dut.obi_wdata_i.value = 0xA000_0000 + i
            dut.obi_aid_i.value   = i & 1

            # Wait for gnt
            for _ in range(32):
                await RisingEdge(dut.clk_i)
                gnt    = int(dut.obi_gnt_o.value)
                rvalid = int(dut.obi_rvalid_o.value)
                if gnt:
                    # R-21.3: rvalid must be 0 in the same cycle as req&gnt=1
                    # (this is also R-5, tested here as a dependency-angle check)
                    if rvalid:
                        raise UVMError(
                            f"R-21.3/R-5 VIOLATION [txn {i}]: rvalid=1 in same cycle "
                            f"as req&gnt=1 at addr=0x{addr:08x}; indicates rvalid "
                            f"combinatorially reflects req or gnt"
                        )
                    break
            else:
                raise UVMError(f"R-21.3 MULTI: gnt timeout txn {i}")

            dut.obi_req_i.value = 0

            # Consume rvalid
            for _ in range(32):
                await RisingEdge(dut.clk_i)
                if int(dut.obi_rvalid_o.value):
                    break
            else:
                raise UVMError(f"R-21.3 MULTI: rvalid timeout txn {i}")

            self.logger.info(
                f"R-21.3 MULTI [{i}]: req&gnt cycle had rvalid=0 — PASS"
            )

        self.logger.info(f"R-21.3 MULTI: {N} transactions verified — ALL PASSED")
        self.drop_objection()


# ---------------------------------------------------------------------------
# cocotb entry points
# ---------------------------------------------------------------------------

@cocotb.test()
async def test_r213_no_comb_rvalid(dut):
    """R-21.3: rvalid must not combinatorially depend on req."""
    await uvm_root().run_test("TestR213NoCombRvalid")


@cocotb.test()
async def test_r22_no_comb_gnt(dut):
    """R-22: gnt must not combinatorially depend on OBI inputs (COMB_GNT=False)."""
    await uvm_root().run_test("TestR22NoCombGnt")


@cocotb.test()
async def test_r213_multi_req_toggle(dut):
    """R-21.3: rvalid=0 on accepted cycle across N transactions."""
    await uvm_root().run_test("TestR213MultiReqToggle")
