// DEPRECATED — canonical location is now fits/duts/sram/dut_top.sv
// This file is kept for reference only and is not compiled by any Makefile.
//
// Copyright 2026 FZI Forschungszentrum Informatik
// SPDX-License-Identifier: Apache-2.0
//
// DUT wrapper for OBI–SRAM compliance testing.
//
// Exposes flat OBI signals so cocotb can drive/sample individual wires, then
// packs them into the OBI request struct expected by obi_sram_shim.
// obi_sram_shim bridges the OBI bus to raw SRAM signals, which are wired to
// a tc_sram_impl behavioural memory.
//
// gnt_i is tied to 1'b1 (SRAM always ready) matching croc_domain.sv.

`include "obi/typedef.svh"

module dut_top #(
  parameter int unsigned SramNumWords = 512
) (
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
  output logic        obi_err_o
);

  // -----------------------------------------------------------------------
  // OBI configuration: 32-bit data/addr, IdWidth=1, no optional features.
  // UseRReady=0 → manager must accept every rvalid without backpressure.
  // CombGnt=0   → gnt is not required to be combinatorial from req.
  // -----------------------------------------------------------------------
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

  // Expand OBI_TYPEDEF_DEFAULT_ALL into:
  //   dut_obi_a_optional_t  (= logic, 1-bit dummy)
  //   dut_obi_a_chan_t       (addr, we, be, wdata, aid, a_optional)
  //   dut_obi_req_t          (a_chan + req, no rready)
  //   dut_obi_r_optional_t   (= logic, 1-bit dummy)
  //   dut_obi_r_chan_t        (rdata, rid, err, r_optional)
  //   dut_obi_rsp_t           (r_chan + gnt + rvalid)
  `OBI_TYPEDEF_DEFAULT_ALL(dut_obi, ObiCfg)

  dut_obi_req_t obi_req;
  dut_obi_rsp_t obi_rsp;

  // Pack flat inputs → OBI request struct
  always_comb begin
    obi_req             = '0;
    obi_req.req         = obi_req_i;
    obi_req.a.addr      = obi_addr_i;
    obi_req.a.we        = obi_we_i;
    obi_req.a.be        = obi_be_i;
    obi_req.a.wdata     = obi_wdata_i;
    obi_req.a.aid       = obi_aid_i;
    // a_optional is a 1-bit dummy; leave 0
  end

  // Unpack OBI response struct → flat outputs
  assign obi_gnt_o    = obi_rsp.gnt;
  assign obi_rvalid_o = obi_rsp.rvalid;
  assign obi_rdata_o  = obi_rsp.r.rdata;
  assign obi_rid_o    = obi_rsp.r.rid;
  assign obi_err_o    = obi_rsp.r.err;

  // -----------------------------------------------------------------------
  // SRAM interface
  // -----------------------------------------------------------------------
  // $clog2(512) = 9; the shim outputs a byte address, we strip the 2 LSBs
  // to get the word address for the SRAM array.
  localparam int unsigned SramAddrWidth = $clog2(SramNumWords); // = 9

  logic                    sram_req;
  logic                    sram_we;
  logic                    sram_gnt;
  logic [31:0]             sram_byte_addr;
  logic [SramAddrWidth-1:0] sram_word_addr;
  logic [31:0]             sram_wdata;
  logic [ 3:0]             sram_be;
  logic [31:0]             sram_rdata;
  logic                    sram_impl_o_unused;

  // Byte address [SramAddrWidth+1:2] = word index (strips 2 LSBs)
  assign sram_word_addr = sram_byte_addr[SramAddrWidth+1:2];

  // SRAM is always immediately ready (matches croc_domain behaviour)
  assign sram_gnt = 1'b1;

  // -----------------------------------------------------------------------
  // OBI → SRAM shim
  // -----------------------------------------------------------------------
  obi_sram_shim #(
    .ObiCfg    ( ObiCfg        ),
    .obi_req_t ( dut_obi_req_t ),
    .obi_rsp_t ( dut_obi_rsp_t )
  ) i_shim (
    .clk_i,
    .rst_ni,
    .obi_req_i ( obi_req        ),
    .obi_rsp_o ( obi_rsp        ),
    .req_o     ( sram_req       ),
    .we_o      ( sram_we        ),
    .addr_o    ( sram_byte_addr ),
    .wdata_o   ( sram_wdata     ),
    .be_o      ( sram_be        ),
    .gnt_i     ( sram_gnt       ),
    .rdata_i   ( sram_rdata     )
  );

  // -----------------------------------------------------------------------
  // Behavioural SRAM (tc_sram_impl with default logic impl ports)
  // -----------------------------------------------------------------------
  tc_sram_impl #(
    .NumWords  ( SramNumWords ),
    .DataWidth ( 32           ),
    .NumPorts  ( 1            ),
    .Latency   ( 1            )
  ) i_sram (
    .clk_i,
    .rst_ni,
    .impl_i  ( 1'b0               ),
    .impl_o  ( sram_impl_o_unused ),
    .req_i   ( sram_req           ),
    .we_i    ( sram_we            ),
    .addr_i  ( sram_word_addr     ),
    .wdata_i ( sram_wdata         ),
    .be_i    ( sram_be            ),
    .rdata_o ( sram_rdata         )
  );

endmodule
