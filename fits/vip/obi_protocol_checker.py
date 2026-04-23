"""OBI Protocol Checker (passive VIP component).

Runs in parallel with every test, sampling every rising clock edge.
Raises UVMError immediately on any detected protocol violation.

Requirements checked (OBI v1.6.0 §3.3):

  R-2.1   : req=0 during reset assertion (rst_ni=0)
  R-2.2   : rvalid=0 during reset assertion (rst_ni=0)
  R-3.1.1 : Manager keeps A-channel signals stable during the address phase
             (from req=1 until req&gnt=1 — wdata excluded for reads per spec note)
  R-3.1.2 : Manager shall not de-assert req before address phase completes
             (req must stay high until the cycle where req=1 AND gnt=1)
  R-5     : Response phase shall not start in the same cycle that the address
             phase completes (rvalid must be 0 on the cycle where req&gnt=1)
  R-6     : Response phase transfers are issued in the same order as address
             phase transfers (verified implicitly via the R-10 FIFO pairing)
  R-10    : The subordinate shall mirror aid via rid for every transaction
             (rid of the response must equal aid of the matching request)

Requirements that are N/A for this DUT configuration
(UseRReady=0, CombGnt=0, IdWidth=1, no A-ext, no integrity):

  R-4.1.1 / R-4.1.2 : response phase is exactly 1 cycle (rready=1 always),
                       stability and non-retraction are trivially satisfied
  R-11–R-13           : no A-extension support (atop/exokay absent)
  R-14–R-17           : no interface integrity signals (reqpar, gntpar, …)
  R-18–R-20           : no achk/rchk signals
  R-21.1, R-21.2, R-26: manager-side requirements — satisfied by construction of
                         our compliant driver
  R-24, R-25          : multi-link isolation — single OBI link, N/A
"""

import collections
from typing import NoReturn
from cocotb.triggers import RisingEdge
from pyuvm import uvm_component, ConfigDB, UVMError


class ObiProtocolChecker(uvm_component):
    """Cycle-accurate passive protocol compliance checker for OBI v1.6.0."""

    def build_phase(self):
        self.dut = ConfigDB().get(self, "", "DUT")
        self._violation_count = 0

    async def run_phase(self):
        dut = self.dut

        # ---- A-channel tracking ------------------------------------------
        # req_active : True while an address phase is in progress
        # a_snapshot : signal values captured when req first went high
        req_active: bool = False
        a_snapshot: dict = {}

        # In-order queue of accepted A-channel transfers (oldest first).
        # Each entry: {"aid": int, "accept_cycle": int}
        # Entries are popped and matched against R-channel responses for R-10/R-6.
        a_accepted: collections.deque = collections.deque()

        cycle: int = 0

        while True:
            await RisingEdge(dut.clk_i)
            cycle += 1

            # ------------------------------------------------------------------
            # Read control signals; skip if not yet driven (early-sim X/Z state)
            # ------------------------------------------------------------------
            try:
                rst    = int(dut.rst_ni.value)
                req    = int(dut.obi_req_i.value)
                gnt    = int(dut.obi_gnt_o.value)
                rvalid = int(dut.obi_rvalid_o.value)
            except (ValueError, TypeError):
                continue   # signal has X/Z — skip this cycle

            # ==================================================================
            # R-2.1 / R-2.2 — requirements during reset
            # ==================================================================
            if not rst:
                if req:
                    self._fail("R-2.1", cycle,
                        "req=1 while rst_ni=0; manager must drive req low during reset")
                if rvalid:
                    self._fail("R-2.2", cycle,
                        "rvalid=1 while rst_ni=0; subordinate must keep rvalid low during reset")
                # Clear state while in reset
                req_active = False
                a_snapshot = {}
                a_accepted.clear()
                continue

            # ------------------------------------------------------------------
            # Read the full A/R channel buses (only meaningful out of reset)
            # ------------------------------------------------------------------
            try:
                addr  = int(dut.obi_addr_i.value)
                we    = int(dut.obi_we_i.value)
                be    = int(dut.obi_be_i.value)
                wdata = int(dut.obi_wdata_i.value)
                aid   = int(dut.obi_aid_i.value)
                rid   = int(dut.obi_rid_o.value)
            except (ValueError, TypeError):
                continue

            # ==================================================================
            # A-channel state machine
            # ==================================================================
            #
            #   ┌─────────┐  req=1            ┌──────────────┐
            #   │  IDLE   │ ──────────────────►│ ADDR_PHASE   │
            #   └─────────┘  (take snapshot)  └──────┬───────┘
            #        ▲                               │
            #        │         req=1, gnt=1          │ req=0 before gnt → R-3.1.2
            #        │         (transfer accepted)   ▼
            #        └────────────────────────── violation
            #
            # When req&gnt=1 in the SAME cycle req first went high (immediate
            # accept): that is a valid single-cycle address phase.

            if not req_active:
                if req:
                    # Beginning of an address phase — capture snapshot
                    a_snapshot = {
                        "addr":  addr,
                        "we":    we,
                        "be":    be,
                        "wdata": wdata,
                        "aid":   aid,
                    }
                    req_active = True

                    if gnt:
                        # Immediate accept in the first cycle
                        self._check_r5(rvalid, cycle, len(a_accepted))
                        a_accepted.append({"aid": aid, "cycle": cycle})
                        req_active = False
                        a_snapshot = {}
                # req=0, gnt=0/1 while idle → no-op (R-3.2.1 allows gnt any time)

            else:
                # We are inside an address phase (req was high, gnt not yet seen)
                if req:
                    # ----------------------------------------------------------
                    # R-3.1.1 — A-channel signals must remain stable
                    # (wdata is excluded from this requirement for READ txns)
                    # ----------------------------------------------------------
                    stable = (
                        addr  == a_snapshot["addr"] and
                        we    == a_snapshot["we"]   and
                        be    == a_snapshot["be"]   and
                        aid   == a_snapshot["aid"]
                    )
                    if a_snapshot["we"] == 1:
                        stable = stable and (wdata == a_snapshot["wdata"])

                    if not stable:
                        self._fail("R-3.1.1", cycle,
                            f"A-channel signal changed during the address phase. "
                            f"Captured: addr=0x{a_snapshot['addr']:08x} "
                            f"we={a_snapshot['we']} be=0b{a_snapshot['be']:04b} "
                            f"wdata=0x{a_snapshot['wdata']:08x} aid={a_snapshot['aid']}; "
                            f"current: addr=0x{addr:08x} we={we} "
                            f"be=0b{be:04b} wdata=0x{wdata:08x} aid={aid}")

                    if gnt:
                        # Last cycle of the address phase
                        self._check_r5(rvalid, cycle, len(a_accepted))
                        a_accepted.append({"aid": aid, "cycle": cycle})
                        req_active = False
                        a_snapshot = {}
                    # else: still waiting for gnt, continue

                else:
                    # ===========================================================
                    # R-3.1.2 — req de-asserted before gnt
                    # ===========================================================
                    self._fail("R-3.1.2", cycle,
                        "req de-asserted before gnt; manager must hold req high "
                        "until the cycle where req=1 AND gnt=1")

            # ==================================================================
            # R-channel checks (R-4.1, R-6, R-10)
            # ==================================================================
            if rvalid:
                if not a_accepted:
                    self._fail("R-4.1", cycle,
                        "rvalid=1 with no pending accepted A-channel transfer; "
                        "subordinate must not issue responses without prior requests")
                else:
                    pending = a_accepted.popleft()
                    # R-10: rid must mirror the aid of the corresponding request
                    if rid != pending["aid"]:
                        self._fail("R-10", cycle,
                            f"rid={rid} does not mirror aid={pending['aid']} "
                            f"(request accepted at cycle {pending['cycle']}); "
                            f"subordinate must return aid unchanged via rid (R-10)")

    # --------------------------------------------------------------------------
    def _check_r5(self, rvalid: int, cycle: int, pending_count: int):
        """R-5: the response for THIS transaction must not start in the same
        cycle its address phase completes (req&gnt=1).

        The key subtlety for pipelined OBI: when rvalid=1 coincides with
        req&gnt=1 of a NEW transaction, the rvalid belongs to the OLDEST
        outstanding transaction (not the one being accepted right now).
        That is R-5 compliant — the older transaction's response starts one
        or more cycles after its own req&gnt cycle.

        A genuine R-5 violation only occurs when pending_count == 0, meaning
        there are no older transactions in flight and the rvalid can only
        belong to the transaction being accepted in this exact cycle.
        """
        if rvalid and pending_count == 0:
            self._fail("R-5", cycle,
                "rvalid=1 in the same cycle as req&gnt=1 with no prior "
                "outstanding transactions; the response for this transaction "
                "cannot start before its own address phase completes — "
                "the earliest rvalid=1 is the cycle AFTER req&gnt are sampled high")

    def _fail(self, req_id: str, cycle: int, msg: str) -> NoReturn:
        self._violation_count += 1
        full_msg = f"OBI {req_id} VIOLATION [cycle {cycle:5d}]: {msg}"
        self.logger.error(full_msg)
        raise UVMError(full_msg)
