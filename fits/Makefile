# OBI–SRAM integration compliance suite
# Uses cocotb + pyuvm on top of Verilator (default) or icarus.
#
# Quick start:
#   make deps          – install Python dependencies
#   make               – run all compliance tests
#   make TEST=test_r3_handshake  – run one test
#   make SIM=icarus    – use Icarus Verilog instead
#   make WAVES=1       – generate FST waveform (Verilator only)

# --------------------------------------------------------------------------
# Simulator selection
# --------------------------------------------------------------------------
SIM            ?= verilator
TOPLEVEL_LANG   = verilog
TOPLEVEL        = dut_top

# --------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------
FITS_DIR  := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))
REPO_ROOT := $(abspath $(FITS_DIR)/..)
RTL       := $(REPO_ROOT)/rtl

# --------------------------------------------------------------------------
# RTL source list (order matters: packages before modules)
# --------------------------------------------------------------------------
VERILOG_SOURCES := \
    $(RTL)/common_cells/cf_math_pkg.sv    \
    $(RTL)/obi/obi_pkg.sv                 \
    $(RTL)/obi/obi_sram_shim.sv           \
    $(RTL)/tech_cells_generic/tc_sram.sv  \
    $(RTL)/tech_cells_generic/tc_sram_impl.sv \
    $(FITS_DIR)/tb/dut_top.sv

# --------------------------------------------------------------------------
# Compile flags
# --------------------------------------------------------------------------
# Include path for `obi/typedef.svh`
COMPILE_ARGS += -I$(RTL)/obi/include

ifeq ($(SIM),verilator)
    COMPILE_ARGS += -Wno-WIDTHTRUNC -Wno-WIDTHEXPAND -Wno-UNSIGNED
    ifeq ($(WAVES),1)
        EXTRA_ARGS += --trace-fst --trace-structs
    endif
endif

ifeq ($(SIM),icarus)
    COMPILE_ARGS += -g2012
endif

# --------------------------------------------------------------------------
# Test selection
# --------------------------------------------------------------------------
# Core (existing) tests
ALL_TESTS_CORE := handshake rsp_per_transfer write_read \
                  byte_enable reset

# New conformance tests (R1–R28 coverage)
ALL_TESTS_NEW  := r_channel ordering addr_align \
                  transaction_id dependencies be_full

ALL_TESTS := $(ALL_TESTS_CORE) $(ALL_TESTS_NEW)

comma := ,

ifdef TEST
    MODULE := tests.test_$(TEST)
else
    MODULE := $(shell echo $(addprefix tests.test_,$(ALL_TESTS)) | tr ' ' ',')
endif

# --------------------------------------------------------------------------
# Python path: add fits/ root so `import vip.*` and `import tests.*` resolve
# --------------------------------------------------------------------------
export PYTHONPATH := $(FITS_DIR):$(PYTHONPATH)

# --------------------------------------------------------------------------
# cocotb standard makefile
# --------------------------------------------------------------------------
include $(shell cocotb-config --makefiles)/Makefile.sim

# --------------------------------------------------------------------------
# Convenience targets
# --------------------------------------------------------------------------
.PHONY: deps clean-all waves

deps:
	pip install -r $(FITS_DIR)/requirements.txt

waves: WAVES=1
waves: all

clean-all: clean
	rm -rf sim_build __pycache__ results.xml *.fst dump.fst

# Run a single named test, e.g.: make run TEST=test_reset
run: all
