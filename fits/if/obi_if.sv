// Copyright 2026 FZI Forschungszentrum Informatik
// SPDX-License-Identifier: Apache-2.0
//
// OBI v1.6.0 SystemVerilog Interface
//
// Derived from fits/spec/obi.yaml (revision v1.6.0).
// Source: https://github.com/openhwgroup/obi/blob/main/OBI-v1.6.0.pdf
//
// Uses obi_pkg::obi_cfg_t (rtl/obi/obi_pkg.sv) as the single config parameter.
// Field mapping from obi_pkg::obi_cfg_t:
//
//   CFG.AddrWidth                 → addr width
//   CFG.DataWidth                 → rdata/wdata width; be width = DataWidth/8
//   CFG.IdWidth                   → aid/rid width (0 = absent, tied off per R-28)
//   CFG.UseRReady                 → rready present; tie 1'b1 when absent
//   CFG.CombGnt                   → gnt may combinatorially depend on req inputs
//   CFG.Integrity                 → reqpar/gntpar/achk/rvalidpar/rreadypar/rchk present
//   CFG.BeFull                    → R-8: non-contiguous and be=0 allowed
//   CFG.OptionalCfg.AUserWidth    → auser width (0 = absent)
//   CFG.OptionalCfg.WUserWidth    → wuser width (0 = absent)
//   CFG.OptionalCfg.RUserWidth    → ruser width (0 = absent)
//   CFG.OptionalCfg.MidWidth      → mid width   (0 = absent)
//   CFG.OptionalCfg.AChkWidth     → achk width  (0 = absent, requires Integrity)
//   CFG.OptionalCfg.RChkWidth     → rchk width  (0 = absent, requires Integrity)
//   CFG.OptionalCfg.UseAtop       → atop/exokay present (HAS_A_EXT)
//   CFG.OptionalCfg.UseMemtype    → memtype present
//   CFG.OptionalCfg.UseProt       → prot present
//   CFG.OptionalCfg.UseDbg        → dbg present
//
// Signal presence (R-28, §3.7):
//   Absent optional signals must be tied off at the value in the tieoff column.
//   Zero-width safe widths use the (W > 0) ? W : 1 pattern; signals with
//   absent-flag = 0 are still present as ports but carry no semantic meaning.

`ifndef OBI_IF_SV
`define OBI_IF_SV

interface obi_if
  import obi_pkg::*;
#(
    parameter obi_cfg_t CFG = ObiDefaultConfig
) (
    input logic clk_i,  // bus clock — all transfers timed to rising edge
    input logic rst_ni  // active-LOW synchronous reset (R-2.1, R-2.2)
);

  // --------------------------------------------------------------------------
  // Derived widths (safe against zero-width parameters)
  // --------------------------------------------------------------------------
  localparam int unsigned BeW = CFG.DataWidth / 8;
  localparam int unsigned IdW = (CFG.IdWidth > 0) ? CFG.IdWidth : 1;
  localparam int unsigned AuserW = (CFG.OptionalCfg.AUserWidth > 0) ? CFG.OptionalCfg.AUserWidth : 1;
  localparam int unsigned WuserW = (CFG.OptionalCfg.WUserWidth > 0) ? CFG.OptionalCfg.WUserWidth : 1;
  localparam int unsigned RuserW = (CFG.OptionalCfg.RUserWidth > 0) ? CFG.OptionalCfg.RUserWidth : 1;
  localparam int unsigned MidW = (CFG.OptionalCfg.MidWidth > 0) ? CFG.OptionalCfg.MidWidth : 1;
  localparam int unsigned AchkW = (CFG.OptionalCfg.AChkWidth > 0) ? CFG.OptionalCfg.AChkWidth : 1;
  localparam int unsigned RchkW = (CFG.OptionalCfg.RChkWidth > 0) ? CFG.OptionalCfg.RChkWidth : 1;

  // Presence flags
  localparam bit HasId = (CFG.IdWidth > 0);
  localparam bit HasAuser = (CFG.OptionalCfg.AUserWidth > 0);
  localparam bit HasWuser = (CFG.OptionalCfg.WUserWidth > 0);
  localparam bit HasRuser = (CFG.OptionalCfg.RUserWidth > 0);
  localparam bit HasMid = (CFG.OptionalCfg.MidWidth > 0);
  localparam bit HasAchk = (CFG.OptionalCfg.AChkWidth > 0) & CFG.Integrity;
  localparam bit HasRchk = (CFG.OptionalCfg.RChkWidth > 0) & CFG.Integrity;
  localparam bit HasAExt = CFG.OptionalCfg.UseAtop;  // atop + exokay
  localparam bit HasMemtype = CFG.OptionalCfg.UseMemtype;
  localparam bit HasProt = CFG.OptionalCfg.UseProt;
  localparam bit HasDbg = CFG.OptionalCfg.UseDbg;

  // --------------------------------------------------------------------------
  // A-channel — mandatory
  // --------------------------------------------------------------------------
  logic                     req;  // R-3: address transfer request
  logic [CFG.AddrWidth-1:0] addr;  // R-3.1.1: stable during address phase
  logic                     we;  // write enable; tieoff 1'b0 (read-only ports)
  logic [          BeW-1:0] be;  // byte enable; tieoff {BeW{1'b1}}
  logic [CFG.DataWidth-1:0] wdata;  // write data; tieoff 'b0
  logic                     gnt;  // subordinate → manager; R-3 accept

  // --------------------------------------------------------------------------
  // A-channel — optional
  // --------------------------------------------------------------------------
  logic [          IdW-1:0] aid;  // R-10: txn id; tieoff 'b0 when HasId=0
  logic [       AuserW-1:0] auser;  // addr-phase user; tieoff 'b0 when HasAuser=0
  logic [       WuserW-1:0] wuser;  // write-data user; tieoff 'b0 when HasWuser=0
  logic [         MidW-1:0] mid;  // manager ID;      tieoff 'b0 when HasMid=0
  logic [              5:0] atop;  // atomic op (obi_pkg::atop_t); tieoff DefaultAtop when HasAExt=0
  logic [              1:0] memtype;  // memory type (obi_pkg::memtype_t); tieoff DefaultMemtype
  logic [              2:0] prot;  // protection  (obi_pkg::prot_t);    tieoff DefaultProt
  logic                     dbg;  // debug access; tieoff 1'b0 when HasDbg=0

  // A-channel integrity (R-14–R-17; present when CFG.Integrity)
  logic                     reqpar;  // odd parity of req; manager → subordinate
  logic                     gntpar;  // odd parity of gnt; subordinate → manager
  logic [        AchkW-1:0] achk;  // checksum over A-channel (excl. achk)

  // --------------------------------------------------------------------------
  // R-channel — mandatory
  // --------------------------------------------------------------------------
  logic                     rvalid;  // R-4: valid response signals available
  logic [CFG.DataWidth-1:0] rdata;  // read data; tieoff '0 for write-only ports
  logic                     rready;  // R-4: accept; tieoff 1'b1 when CFG.UseRReady=0
  logic                     err;  // error; tieoff 1'b0

  // --------------------------------------------------------------------------
  // R-channel — optional
  // --------------------------------------------------------------------------
  logic [          IdW-1:0] rid;  // R-10: mirrors aid; tieoff 'b0 when HasId=0
  logic [       RuserW-1:0] ruser;  // response user; tieoff 'b0 when HasRuser=0
  logic                     exokay;  // exclusive OK; tieoff 1'b0 when HasAExt=0

  // R-channel integrity (R-18–R-20; present when CFG.Integrity)
  logic                     rvalidpar;  // odd parity of rvalid; subordinate → manager
  logic                     rreadypar;  // odd parity of rready; manager → subordinate
  logic [        RchkW-1:0] rchk;  // checksum over R-channel (excl. rchk)

  // --------------------------------------------------------------------------
  // Modport: manager  (drives A-channel, consumes R-channel)
  // --------------------------------------------------------------------------
  modport manager(
      input clk_i, rst_ni,
      // A-channel out (mandatory)
      output req, addr, we, be, wdata,
      // A-channel in (mandatory)
      input gnt,
      // A-channel out (optional)
      output aid, auser, wuser, mid, atop, memtype, prot, dbg,
      // A-channel integrity
      output reqpar, achk,
      input gntpar,
      // R-channel in (mandatory)
      input rvalid, rdata, err,
      // R-channel out (USE_RREADY)
      output rready,
      // R-channel in (optional)
      input rid, ruser, exokay,
      // R-channel integrity
      input rvalidpar, rchk,
      output rreadypar
  );

  // --------------------------------------------------------------------------
  // Modport: subordinate  (consumes A-channel, drives R-channel)
  // --------------------------------------------------------------------------
  modport subordinate(
      input clk_i, rst_ni,
      // A-channel in (mandatory)
      input req, addr, we, be, wdata,
      // A-channel out (mandatory)
      output gnt,
      // A-channel in (optional)
      input aid, auser, wuser, mid, atop, memtype, prot, dbg,
      // A-channel integrity
      input reqpar, achk,
      output gntpar,
      // R-channel out (mandatory)
      output rvalid, rdata, err,
      // R-channel in (USE_RREADY)
      input rready,
      // R-channel out (optional)
      output rid, ruser, exokay,
      // R-channel integrity
      output rvalidpar, rchk,
      input rreadypar
  );

  // --------------------------------------------------------------------------
  // Modport: monitor  (read-only; for passive VIP / protocol checkers)
  // --------------------------------------------------------------------------
  modport monitor(
      input clk_i, rst_ni,
      // A-channel
      input req, gnt, addr, we, be, wdata,
      input aid, auser, wuser, mid, atop, memtype, prot, dbg,
      input reqpar, gntpar, achk,
      // R-channel
      input rvalid, rready, rdata, err,
      input rid, ruser, exokay,
      input rvalidpar, rreadypar, rchk
  );

endinterface : obi_if

`endif  // OBI_IF_SV
