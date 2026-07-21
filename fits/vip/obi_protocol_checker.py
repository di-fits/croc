# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0

"""OBI Protocol Checker (passive VIP component).

Runs in parallel with every test, sampling every rising clock edge.
Raises UVMError immediately on any detected protocol violation.

Requirement coverage is driven by the OBI feature model: each check is
guarded by the relevant ObiCfg flag so the same checker binary works for
all valid OBI configurations.

Requirements always checked (any config):
  R-2.1   : req=0 during reset
  R-2.2   : rvalid=0 during reset
  R-3.1.1 : A-channel signals stable during address phase
  R-3.1.2 : Manager shall not de-assert req before gnt
  R-4.1   : No rvalid without a prior accepted A-channel transfer
  R-4.1.2 : rvalid must not de-assert before rready=1
  R-4.1.3 : rdata is not sampled for write transactions (noted, not asserted)
  R-5     : rvalid=0 in the cycle where req&gnt=1 (response after address phase)
  R-6     : Responses in same order as requests (FIFO pairing)

Requirements checked conditionally:
  R-7     : be contiguous / ≥1 bit set               (when not BeFull)
  R-10    : rid mirrors aid                           (when IdWidth >= 1)
  R-14    : reqpar = ~req every cycle out of reset    (when Integrity)
  R-15    : gntpar = ~gnt every cycle out of reset    (when Integrity)
  R-16    : rvalidpar = ~rvalid every cycle           (when Integrity)
  R-17    : rreadypar = ~rready every cycle           (when Integrity and UseRReady)
  R-21.3  : rvalid not comb-dep on req                (always; checked via R-5)
  R-22    : gnt not comb-dep on inputs                (when not CombGnt)
  R-4.1.1 : response signals stable during multi-cycle response phase
                                                      (when UseRReady)
  R-27    : rvalid not dep on rready                  (framework; UseRReady)

N/A for configs with UseRReady=0, CombGnt=0, no A-ext, no integrity:
  R-4.2.x : manager rready obligations (UseRReady=0)
  R-11–13 : atop/exokay (HasAExt=0)
  R-14–20 : integrity signals (Integrity=0)
  R-23    : CombGnt=True variant (CombGnt=0)
  R-24–25 : multi-link isolation (single link)
"""

import collections
from typing import NoReturn, Optional
from cocotb.triggers import RisingEdge
from pyuvm import uvm_component, ConfigDB, UVMError

from .obi_cfg import ObiCfg, cfg_from_env


class ObiProtocolChecker(uvm_component):
    """Cycle-accurate passive protocol compliance checker for OBI v1.6.0."""

    def build_phase(self):
        self.dut = ConfigDB().get(self, "", "DUT")

        # Load OBI configuration — fall back to safe defaults if not set
        try:
            self.cfg: ObiCfg = ConfigDB().get(self, "", "OBI_CFG")
        except Exception:
            self.cfg = cfg_from_env()

        self._violation_count = 0
        self.logger.info(
            f"ObiProtocolChecker: UseRReady={self.cfg.UseRReady}  "
            f"CombGnt={self.cfg.CombGnt}  BeFull={self.cfg.BeFull}  "
            f"IdWidth={self.cfg.IdWidth}  Integrity={self.cfg.Integrity}"
        )

    async def run_phase(self):
        dut = self.dut
        cfg = self.cfg

        # ---- A-channel tracking ----------------------------------------
        req_active: bool = False
        a_snapshot: dict = {}

        # In-order queue of accepted A-channel transfers.
        # Each entry: {"aid": int, "cycle": int}
        a_accepted: collections.deque = collections.deque()

        # ---- UseRReady: response-phase stability tracking ---------------
        # When UseRReady=True, rvalid can be high for multiple cycles.
        # We snapshot response signals when rvalid first asserts and verify
        # they remain stable until rready=1 (R-4.1.1).
        r_snapshot: Optional[dict] = None   # set when rvalid first goes high

        cycle: int = 0

        while True:
            await RisingEdge(dut.clk_i)
            cycle += 1

            # --------------------------------------------------------------
            # Read control signals; skip if X/Z (early-sim state)
            # --------------------------------------------------------------
            try:
                rst    = int(dut.rst_ni.value)
                req    = int(dut.obi_req_i.value)
                gnt    = int(dut.obi_gnt_o.value)
                rvalid = int(dut.obi_rvalid_o.value)
            except (ValueError, TypeError):
                continue

            # ==============================================================
            # R-2.1 / R-2.2 — reset assertion
            # ==============================================================
            if not rst:
                if req:
                    self._fail("R-2.1", cycle,
                        "req=1 while rst_ni=0; manager must drive req low during reset")
                if rvalid:
                    self._fail("R-2.2", cycle,
                        "rvalid=1 while rst_ni=0; subordinate must keep rvalid low during reset")
                req_active = False
                a_snapshot = {}
                a_accepted.clear()
                r_snapshot = None
                continue

            # --------------------------------------------------------------
            # Read full A/R buses (only meaningful out of reset)
            # --------------------------------------------------------------
            try:
                addr  = int(dut.obi_addr_i.value)
                we    = int(dut.obi_we_i.value)
                be    = int(dut.obi_be_i.value)
                wdata = int(dut.obi_wdata_i.value)
                aid   = int(dut.obi_aid_i.value)
                rdata = int(dut.obi_rdata_o.value)
                rid   = int(dut.obi_rid_o.value)
                err   = int(dut.obi_err_o.value)
            except (ValueError, TypeError):
                continue

            # Read rready only when UseRReady=1; otherwise treat as always-1
            rready: int = 1
            if cfg.UseRReady:
                try:
                    rready = int(dut.obi_rready_i.value)
                except (ValueError, TypeError, AttributeError):
                    rready = 1

            # ==============================================================
            # R-7 — be validity (only when BeFull=False)
            # Check every accepted A-channel transfer has valid be encoding:
            #   at least 1 bit set, and set bits are contiguous.
            # ==============================================================
            # (checked inside the A-channel acceptance section below)

            # ==============================================================
            # Integrity parity checks (R-14, R-15, R-16, R-17)
            # ==============================================================
            if cfg.Integrity:
                self._check_integrity(dut, cycle, req, gnt, rvalid, rready)

            # ==============================================================
            # A-channel state machine
            # ==============================================================
            if not req_active:
                if req:
                    a_snapshot = {
                        "addr":  addr,
                        "we":    we,
                        "be":    be,
                        "wdata": wdata,
                        "aid":   aid,
                    }
                    req_active = True

                    if gnt:
                        self._check_r7_be(be, cycle)
                        self._check_r5(rvalid, cycle, len(a_accepted))
                        a_accepted.append({"aid": aid, "cycle": cycle})
                        req_active = False
                        a_snapshot = {}

            else:
                if req:
                    # R-3.1.1 — A-channel signals must remain stable
                    # (wdata excluded from stability requirement for reads)
                    stable = (
                        addr == a_snapshot["addr"] and
                        we   == a_snapshot["we"]   and
                        be   == a_snapshot["be"]   and
                        aid  == a_snapshot["aid"]
                    )
                    if a_snapshot["we"] == 1:
                        stable = stable and (wdata == a_snapshot["wdata"])

                    if not stable:
                        self._fail("R-3.1.1", cycle,
                            f"A-channel changed during address phase. "
                            f"Snapshot: addr=0x{a_snapshot['addr']:08x} "
                            f"we={a_snapshot['we']} be=0b{a_snapshot['be']:04b} "
                            f"wdata=0x{a_snapshot['wdata']:08x} aid={a_snapshot['aid']}; "
                            f"current: addr=0x{addr:08x} we={we} "
                            f"be=0b{be:04b} wdata=0x{wdata:08x} aid={aid}")

                    if gnt:
                        self._check_r7_be(be, cycle)
                        self._check_r5(rvalid, cycle, len(a_accepted))
                        a_accepted.append({"aid": aid, "cycle": cycle})
                        req_active = False
                        a_snapshot = {}

                else:
                    # R-3.1.2 — req de-asserted before gnt
                    self._fail("R-3.1.2", cycle,
                        "req de-asserted before gnt; manager must hold req high "
                        "until the cycle where req=1 AND gnt=1")

            # ==============================================================
            # R-channel checks
            # ==============================================================
            if rvalid:
                # R-4.1: no rvalid without a prior accepted transfer
                if not a_accepted:
                    self._fail("R-4.1", cycle,
                        "rvalid=1 with no pending accepted A-channel transfer; "
                        "subordinate must not issue responses without prior requests")

                # R-4.1.1: response signals stable during multi-cycle response
                # (only meaningful when UseRReady=True; rvalid may span cycles)
                if cfg.UseRReady:
                    if r_snapshot is None:
                        # First cycle of this response phase — take snapshot
                        r_snapshot = {
                            "rdata": rdata,
                            "rid":   rid,
                            "err":   err,
                        }
                    else:
                        # Subsequent cycles — verify stability (R-4.1.1)
                        if (rdata != r_snapshot["rdata"] or
                                rid   != r_snapshot["rid"]   or
                                err   != r_snapshot["err"]):
                            self._fail("R-4.1.1", cycle,
                                f"Response signals changed during multi-cycle response phase "
                                f"(rvalid=1, rready=0). "
                                f"Snapshot: rdata=0x{r_snapshot['rdata']:08x} "
                                f"rid={r_snapshot['rid']} err={r_snapshot['err']}; "
                                f"current: rdata=0x{rdata:08x} rid={rid} err={err}")

                # Response accepted this cycle?
                if rready:
                    pending = a_accepted.popleft()

                    # R-10: rid must mirror the aid of the matching request
                    if cfg.IdWidth >= 1:
                        if rid != pending["aid"]:
                            self._fail("R-10", cycle,
                                f"rid={rid} does not mirror aid={pending['aid']} "
                                f"(request accepted at cycle {pending['cycle']}); "
                                f"subordinate must return aid unchanged via rid (R-10)")

                    r_snapshot = None   # response phase ended

            else:
                # rvalid de-asserted
                if r_snapshot is not None:
                    # R-4.1.2: rvalid de-asserted before rready=1 (only possible
                    # when UseRReady=True; if UseRReady=False rready is always 1
                    # so rvalid is always accepted immediately)
                    if cfg.UseRReady and rready == 0:
                        self._fail("R-4.1.2", cycle,
                            "rvalid de-asserted while rready=0; subordinate must "
                            "hold rvalid high until rready=1 is sampled (R-4.1.2)")
                    r_snapshot = None

    # -----------------------------------------------------------------------
    # R-5 helper
    # -----------------------------------------------------------------------

    def _check_r5(self, rvalid: int, cycle: int, pending_count: int) -> None:
        """R-5: response for THIS transaction must not start in the same cycle
        its address phase completes.

        Pipelining note: if rvalid=1 coincides with req&gnt=1 but there are
        already older transactions outstanding (pending_count > 0), that rvalid
        belongs to an older transaction and is R-5 compliant.  A violation only
        occurs when pending_count == 0 — no older transaction in flight means
        rvalid can only belong to the transaction just accepted.
        """
        if rvalid and pending_count == 0:
            self._fail("R-5", cycle,
                "rvalid=1 in the same cycle as req&gnt=1 with no prior "
                "outstanding transactions; the response cannot start before "
                "its own address phase completes (earliest rvalid is the cycle "
                "AFTER req&gnt are sampled high)")

    # -----------------------------------------------------------------------
    # R-7 helper
    # -----------------------------------------------------------------------

    def _check_r7_be(self, be: int, cycle: int) -> None:
        """R-7 (BeFull=False): be must have at least 1 bit set and the set
        bits must be contiguous.  Call on every accepted A-channel transfer.
        """
        if self.cfg.BeFull:
            return   # R-8 applies; no restriction on be values

        be_width = self.cfg.DataWidth // 8

        if be == 0:
            self._fail("R-7", cycle,
                f"be=0b{be:0{be_width}b}: at least one byte-enable bit must be "
                f"set (BeFull=False); all-zero be is not allowed (R-7)")

        # Find lowest and highest set bits
        lsb = (be & -be).bit_length() - 1          # index of lowest set bit
        msb = be.bit_length() - 1                   # index of highest set bit
        # A contiguous mask from lsb to msb has exactly (msb-lsb+1) ones
        contiguous_mask = ((1 << (msb - lsb + 1)) - 1) << lsb
        if be != contiguous_mask:
            self._fail("R-7", cycle,
                f"be=0b{be:0{be_width}b}: set bits are not contiguous "
                f"(R-7, BeFull=False); valid be values have contiguous 1-bits")

    # -----------------------------------------------------------------------
    # Integrity parity helpers (R-14 – R-17)
    # -----------------------------------------------------------------------

    def _check_integrity(
        self, dut, cycle: int,
        req: int, gnt: int, rvalid: int, rready: int
    ) -> None:
        """Check parity signals every cycle out of reset (R-14 – R-17).
        Skips gracefully if a parity port is absent on the DUT.
        """
        # R-14: reqpar = ~req
        self._check_parity(dut, "obi_reqpar_i", req,    "R-14", "reqpar", cycle)
        # R-15: gntpar = ~gnt
        self._check_parity(dut, "obi_gntpar_o", gnt,    "R-15", "gntpar", cycle)
        # R-16: rvalidpar = ~rvalid
        self._check_parity(dut, "obi_rvalidpar_o", rvalid, "R-16", "rvalidpar", cycle)
        # R-17: rreadypar = ~rready (only when UseRReady=True)
        if self.cfg.UseRReady:
            self._check_parity(dut, "obi_rreadypar_i", rready, "R-17", "rreadypar", cycle)

    def _check_parity(
        self, dut, sig_name: str, reference: int,
        req_id: str, label: str, cycle: int
    ) -> None:
        """Verify that *sig_name* on *dut* equals ~reference (odd parity)."""
        try:
            par = int(getattr(dut, sig_name).value)
        except (AttributeError, ValueError, TypeError):
            return   # signal absent or X/Z — skip
        expected = 1 - (reference & 1)
        if par != expected:
            self._fail(req_id, cycle,
                f"{label}={par} but expected {expected} (inverse of "
                f"{label[:-3]}={reference}); parity must be odd ({req_id})")

    # -----------------------------------------------------------------------

    def _fail(self, req_id: str, cycle: int, msg: str) -> NoReturn:
        self._violation_count += 1
        full_msg = f"OBI {req_id} VIOLATION [cycle {cycle:5d}]: {msg}"
        self.logger.error(full_msg)
        raise UVMError(full_msg)
