// Copyright 2023 ETH Zurich and University of Bologna.
// Solderpad Hardware License, Version 0.51, see LICENSE for details.
// SPDX-License-Identifier: SHL-0.51
//
// Standalone OBI package for the FITS conformance suite.
//
// Derived from rtl/obi/obi_pkg.sv (Michael Rogenmoser, ETH Zurich).
// Self-contained: no dependency on cf_math_pkg or any other external package.
// The `mux_grow_cfg` helper (which required cf_math_pkg::idx_width) is omitted
// because it is only needed for OBI-MUX interconnect, not for conformance testing.
//
// The package name is intentionally kept as `obi_pkg` so that obi_if.sv and
// typedef.svh macros work unchanged.  Do NOT compile this file in the same
// simulation together with rtl/obi/obi_pkg.sv — choose one per DUT.

package obi_pkg;

  // --------------------------------------------------------------------------
  // Typed aliases for optional A-channel fields
  // --------------------------------------------------------------------------

  /// 6-bit atomic-operation code (R-11)
  typedef logic [5:0] atop_t;

  /// 2-bit memory-type attributes: [0]=bufferable, [1]=cacheable (§3.4.6)
  typedef logic [1:0] memtype_t;

  /// 3-bit protection attributes: [0]=data/instr, [2:1]=privilege level (§3.4.5)
  typedef logic [2:0] prot_t;

  // Default tie-off values for optional signals not present (R-28)
  localparam atop_t    DefaultAtop    = 6'b000000; // no atomic/exclusive transaction
  localparam memtype_t DefaultMemtype = 2'b00;     // non-bufferable, non-cacheable
  localparam prot_t    DefaultProt    = 3'b111;    // data access, Machine mode

  // --------------------------------------------------------------------------
  // Optional-field configuration struct
  // --------------------------------------------------------------------------

  /// Per-link optional signal configuration.
  typedef struct packed {
    bit          UseAtop;     // atop / exokay present (HAS_A_EXT)
    bit          UseMemtype;  // memtype present
    bit          UseProt;     // prot present
    bit          UseDbg;      // dbg present
    int unsigned AUserWidth;  // auser / wuser width (0 = absent)
    int unsigned WUserWidth;  // wuser width (0 = absent)
    int unsigned RUserWidth;  // ruser width (0 = absent)
    int unsigned MidWidth;    // mid width   (0 = absent)
    int unsigned AChkWidth;   // achk width  (0 = absent; requires Integrity)
    int unsigned RChkWidth;   // rchk width  (0 = absent; requires Integrity)
  } obi_optional_cfg_t;

  /// Minimal optional config: no optional signals at all.
  localparam obi_optional_cfg_t ObiMinimalOptionalConfig = '{
    UseAtop:    1'b0,
    UseMemtype: 1'b0,
    UseProt:    1'b0,
    UseDbg:     1'b0,
    AUserWidth:    0,
    WUserWidth:    0,
    RUserWidth:    0,
    MidWidth:      0,
    AChkWidth:     0,
    RChkWidth:     0
  };

  /// Optional config with atomic extension only.
  localparam obi_optional_cfg_t ObiAtopOptionalConfig = '{
    UseAtop:    1'b1,
    UseMemtype: 1'b0,
    UseProt:    1'b0,
    UseDbg:     1'b0,
    AUserWidth:    0,
    WUserWidth:    0,
    RUserWidth:    0,
    MidWidth:      0,
    AChkWidth:     0,
    RChkWidth:     0
  };

  /// Helper function: build a fully-populated optional config.
  function automatic obi_optional_cfg_t obi_all_optional_config(
    int unsigned AUserWidth,
    int unsigned WUserWidth,
    int unsigned RUserWidth,
    int unsigned MidWidth,
    int unsigned AChkWidth,
    int unsigned RChkWidth
  );
    obi_all_optional_config = '{
      UseAtop:          1'b1,
      UseMemtype:       1'b1,
      UseProt:          1'b1,
      UseDbg:           1'b1,
      AUserWidth: AUserWidth,
      WUserWidth: WUserWidth,
      RUserWidth: RUserWidth,
      MidWidth:     MidWidth,
      AChkWidth:   AChkWidth,
      RChkWidth:   RChkWidth
    };
  endfunction

  // --------------------------------------------------------------------------
  // Top-level OBI bus configuration struct
  // --------------------------------------------------------------------------

  /// Complete per-link OBI configuration (§2, §3).
  typedef struct packed {
    bit          UseRReady;   // rready present; if 0, manager always accepts rvalid
    bit          CombGnt;     // R-22/R-23: gnt may combinatorially depend on req
    int unsigned AddrWidth;   // width of addr
    int unsigned DataWidth;   // width of rdata/wdata; be width = DataWidth/8
    int unsigned IdWidth;     // width of aid/rid (0 = absent, tieoff per R-28)
    bit          Integrity;   // reqpar/gntpar/rvalidpar/rreadypar/achk/rchk present
    bit          BeFull;      // R-8: non-contiguous be and be=0 are valid
    obi_optional_cfg_t OptionalCfg;
  } obi_cfg_t;

  /// Build a default OBI config for given widths and optional config.
  function automatic obi_cfg_t obi_default_cfg(
    int unsigned         AddrWidth,
    int unsigned         DataWidth,
    int unsigned         IdWidth,
    obi_optional_cfg_t   OptionalCfg
  );
    obi_default_cfg = '{
      UseRReady:          1'b0,
      CombGnt:            1'b0,
      AddrWidth:     AddrWidth,
      DataWidth:     DataWidth,
      IdWidth:         IdWidth,
      Integrity:          1'b0,
      BeFull:             1'b1,
      OptionalCfg: OptionalCfg
    };
  endfunction

  // --------------------------------------------------------------------------
  // Named presets
  // --------------------------------------------------------------------------

  /// Default OBI config: 32-bit, IdWidth=1, no optional fields.
  /// Matches the croc SoC data-memory bus configuration.
  localparam obi_cfg_t ObiDefaultConfig =
    obi_default_cfg(32, 32, 1, ObiMinimalOptionalConfig);

  // Convenience aliases used in FITS DUT wrappers
  /// Config for the SRAM shim DUT (same as ObiDefaultConfig).
  localparam obi_cfg_t ObiSramConfig = ObiDefaultConfig;

  /// Config for the CLINT DUT.
  localparam obi_cfg_t ObiClintConfig = ObiDefaultConfig;

  // --------------------------------------------------------------------------
  // Atomic operation encoding (R-11)
  // --------------------------------------------------------------------------
  typedef enum atop_t {
    ATOPLR   = 6'h22,
    ATOPSC   = 6'h23,
    AMOSWAP  = 6'h21,
    AMOADD   = 6'h20,
    AMOXOR   = 6'h24,
    AMOAND   = 6'h2C,
    AMOOR    = 6'h28,
    AMOMIN   = 6'h30,
    AMOMAX   = 6'h34,
    AMOMINU  = 6'h38,
    AMOMAXU  = 6'h3C,
    ATOPNONE = 6'h0
  } obi_atop_e;

endpackage
