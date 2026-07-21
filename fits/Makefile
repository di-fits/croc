# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0
#
# FITS OBI Conformance Suite
# ============================================================================
#
# Supports multiple DUTs via the DUT= variable.  Each DUT has a subdirectory
# under fits/duts/ that provides a Makefile.dut fragment defining:
#
#   VERILOG_SOURCES  — ordered list of SV files (packages first)
#   COMPILE_ARGS     — additional compile flags (include paths etc.)
#   ALL_TESTS        — list of test module suffixes to run
#
# Quick start:
#   make                        — run SRAM compliance suite (default)
#   make DUT=sram               — same
#   make DUT=clint              — run CLINT OBI protocol compliance suite
#   make DUT=sram TEST=reset    — run a single test against SRAM
#   make DUT=clint SIM=icarus   — use Icarus instead of Verilator
#   make DUT=sram WAVES=1       — generate FST waveform (Verilator only)
#
# Adding a new IP:
#   1. Create fits/duts/<name>/dut_top.sv  — flat-port OBI wrapper for the IP
#   2. Create fits/duts/<name>/Makefile.dut — set VERILOG_SOURCES and ALL_TESTS
#   3. Run: make DUT=<name>
#   If the IP has custom OBI timing or extra ports, create a DUT-specific base
#   test in fits/duts/<name>/tests/ and override BaseTest.ENV_CLASS as needed.

# ============================================================================
# DUT selection (default: sram)
# ============================================================================
DUT ?= sram

# ============================================================================
# Common paths
# ============================================================================
FITS_DIR  := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))
REPO_ROOT := $(abspath $(FITS_DIR)/..)
RTL       := $(REPO_ROOT)/rtl

# ============================================================================
# Simulator
# ============================================================================
SIM           ?= verilator
TOPLEVEL_LANG  = verilog
TOPLEVEL       = dut_top

# ============================================================================
# Per-DUT artifact isolation
# ============================================================================
SIM_BUILD              ?= sim_build_$(DUT)
export COCOTB_RESULTS_FILE ?= results_$(DUT).xml

# ============================================================================
# Load DUT-specific VERILOG_SOURCES, COMPILE_ARGS, ALL_TESTS
# ============================================================================
include $(FITS_DIR)duts/$(DUT)/Makefile.dut

# ============================================================================
# Common compile flags (applied after DUT-specific flags)
# ============================================================================
ifeq ($(SIM),verilator)
    COMPILE_ARGS += -Wno-WIDTHTRUNC -Wno-WIDTHEXPAND -Wno-UNSIGNED
    ifeq ($(WAVES),1)
        EXTRA_ARGS += --trace-fst --trace-structs
    endif
endif

ifeq ($(SIM),icarus)
    COMPILE_ARGS += -g2012
endif

# ============================================================================
# Test module selection
# ============================================================================
comma := ,

ifdef TEST
    # Run a single test: make TEST=reset  (or TEST=test_reset — both work)
    TEST_STEM := $(patsubst test_%,%,$(TEST))
    COCOTB_TEST_MODULES := tests.test_$(TEST_STEM)
else
    COCOTB_TEST_MODULES := $(shell echo $(addprefix tests.test_,$(ALL_TESTS)) | tr ' ' ',')
endif

# ============================================================================
# OBI feature model — paths exported so VIP components can find them
# ============================================================================
export OBI_DUT_CONFIG    := $(FITS_DIR)duts/$(DUT)/config.yaml
export OBI_FEATURES_PATH := $(FITS_DIR)spec/obi_features.yaml

# ============================================================================
# Python path: fits/ root so `import vip.*`, `import tests.*` resolve
# ============================================================================
export PYTHONPATH := $(FITS_DIR):$(PYTHONPATH)

# ============================================================================
# cocotb standard makefile
# ============================================================================
include $(shell cocotb-config --makefiles)/Makefile.sim

# ============================================================================
# Convenience targets
# ============================================================================
.PHONY: deps clean-all waves list-duts

deps:
	pip install -r $(FITS_DIR)/requirements.txt

waves: WAVES=1
waves: all

clean-all: clean
	rm -rf sim_build_$(DUT) __pycache__ results_$(DUT).xml *.fst dump.fst

clean-all-duts:
	rm -rf sim_build_* results_*.xml __pycache__ *.fst dump.fst

list-duts:
	@echo "Available DUTs:"
	@ls $(FITS_DIR)duts/ | sed 's/^/  /'
