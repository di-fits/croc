// Copyright 2026 FZI Forschungszentrum Informatik
// SPDX-License-Identifier: Apache-2.0
//
// DUT wrapper for OBI–CLINT compliance testing.
//
// Exposes flat OBI signals so cocotb can drive/sample individual wires, then
// packs them into the OBI request struct expected by clint.sv.
//
// CLINT OBI behaviour (from clint.sv):
//   gnt     = 1'b1           (always grant, no stalling)
//   rvalid  = obi_req_q.req  (registered: response arrives 1 cycle after request)
//
// This gives the same timing profile as the SRAM shim:
//   UseRReady=0, CombGnt=0, 1-cycle latency → all OBI protocol tests pass.
//
// Extra ports beyond the OBI signals:
//   rtc_i          — real-time clock input for mtime counter
//                    Tie to 0 during pure OBI protocol tests (mtime stays 0).
//   software_irq_o — msip interrupt output (observable, not driven by tests)
//   timer_irq_o    — timer interrupt output (observable, not driven by tests)

`include "obi/typedef.svh"

module dut_top (
  input  logic clk_i,
  input  logic rst_ni,

  // OBI A-channel (manager → subordinate)
  input  logic        obi_req_i,
  input  logic [31:0] obi_addr_i,
  input  logic        obi_we_i,
  input  logic [ 3:0] obi_be_i,
  input  logic [31:0] obi_wdata_i,
  input  logic [ 0:0] obi_aid_i,

  // OBI A-channel response (subordinate → manager)
  output logic        obi_gnt_o,

  // OBI R-channel (subordinate → manager)
  output logic        obi_rvalid_o,
  output logic [31:0] obi_rdata_o,
  output logic [ 0:0] obi_rid_o,
  output logic        obi_err_o,

  // CLINT-specific ports
  input  logic        rtc_i,          // RTC clock; tie to 0 for OBI-only testing
  output logic        software_irq_o, // msip interrupt
  output logic        timer_irq_o     // timer interrupt
);

  // -------------------------------------------------------------------------
  // OBI configuration: 32-bit, IdWidth=1, UseRReady=0, CombGnt=0.
  // Matches ObiClintConfig / ObiDefaultConfig in fits/if/obi_pkg.sv.
  // -------------------------------------------------------------------------
  localparam obi_pkg::obi_cfg_t ObiCfg = '{
    UseRReady:   1'b0,
    CombGnt:     1'b0,
    AddrWidth:   32,
    DataWidth:   32,
    IdWidth:      1,
    Integrity:   1'b0,
    BeFull:      1'b1,
    OptionalCfg: obi_pkg::ObiMinimalOptionalConfig
  };

  // Generate the packed struct types from the config
  `OBI_TYPEDEF_DEFAULT_ALL(clint_obi, ObiCfg)

  clint_obi_req_t obi_req;
  clint_obi_rsp_t obi_rsp;

  // Pack flat inputs → OBI request struct
  always_comb begin
    obi_req             = '0;
    obi_req.req         = obi_req_i;
    obi_req.a.addr      = obi_addr_i;
    obi_req.a.we        = obi_we_i;
    obi_req.a.be        = obi_be_i;
    obi_req.a.wdata     = obi_wdata_i;
    obi_req.a.aid       = obi_aid_i;
  end

  // Unpack OBI response struct → flat outputs
  assign obi_gnt_o    = obi_rsp.gnt;
  assign obi_rvalid_o = obi_rsp.rvalid;
  assign obi_rdata_o  = obi_rsp.r.rdata;
  assign obi_rid_o    = obi_rsp.r.rid;
  assign obi_err_o    = obi_rsp.r.err;

  // -------------------------------------------------------------------------
  // CLINT instance
  // -------------------------------------------------------------------------
  clint #(
    .obi_req_t     ( clint_obi_req_t ),
    .obi_rsp_t     ( clint_obi_rsp_t ),
    .RtcSyncStages ( 2               )
  ) i_clint (
    .clk_i,
    .rst_ni,
    .rtc_i,
    .software_irq_o,
    .timer_irq_o,
    .obi_req_i ( obi_req ),
    .obi_rsp_o ( obi_rsp )
  );

endmodule
