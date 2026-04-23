# Copyright (c) 2026 ETH Zurich and University of Bologna.
# Licensed under the Apache License, Version 2.0, see LICENSE for details.
# SPDX-License-Identifier: Apache-2.0
#
# Gate-level simulation flist.
# Combines:
#   - RTL packages required by the testbench (no RTL implementations)
#   - Yosys synthesized netlist
#   - IHP PDK behavioral cell models (tech.f)
#   - Testbench and VIP

# Include directories (needed by packages and testbench)
+incdir+../rtl/common_cells/include
+incdir+../rtl/obi/include

# Defines
+define+TARGET_IHP13
+define+TARGET_NETLIST_YOSYS
+define+TARGET_SYNTHESIS
+define+TARGET_VERILATOR
+define+SYNTHESIS
+define+VERILATOR
+define+COMMON_CELLS_ASSERTS_OFF=1

# Packages required by the testbench (resolved at elaboration, not in the netlist)
../rtl/common_cells/cf_math_pkg.sv
../rtl/obi/obi_pkg.sv
../rtl/croc_pkg.sv
../rtl/user_pkg.sv
../rtl/soc_ctrl/soc_ctrl_regs_pkg.sv

# Testbench helpers instantiated by the VIP
../rtl/common_verification/clk_rst_gen.sv
../rtl/riscv-dbg/dm_pkg.sv
../rtl/riscv-dbg/tb/jtag_test_simple.sv

# IHP PDK behavioral models (standard cells + SRAMs)
../ihp13/pdk/ihp-sg13g2/libs.ref/sg13g2_stdcell/verilog/sg13g2_stdcell.v
../ihp13/pdk/ihp-sg13g2/libs.ref/sg13g2_sram/verilog/RM_IHPSG13_1P_core_behavioral_bm_bist.v
../ihp13/pdk/ihp-sg13g2/libs.ref/sg13g2_sram/verilog/RM_IHPSG13_1P_64x64_c2_bm_bist.v
../ihp13/pdk/ihp-sg13g2/libs.ref/sg13g2_sram/verilog/RM_IHPSG13_1P_256x64_c2_bm_bist.v
../ihp13/pdk/ihp-sg13g2/libs.ref/sg13g2_sram/verilog/RM_IHPSG13_1P_512x64_c2_bm_bist.v
../ihp13/pdk/ihp-sg13g2/libs.ref/sg13g2_sram/verilog/RM_IHPSG13_1P_1024x64_c2_bm_bist.v
../ihp13/pdk/ihp-sg13g2/libs.ref/sg13g2_sram/verilog/RM_IHPSG13_1P_2048x64_c2_bm_bist.v
../ihp13/pdk/ihp-sg13g2/libs.ref/sg13g2_sram/verilog/RM_IHPSG13_1P_256x48_c2_bm_bist.v

# Synthesized gate-level netlist (replaces all RTL implementations)
../yosys/out/croc_yosys.v

# Testbench
../rtl/test/tb_croc_pkg.sv
../rtl/test/croc_vip.sv
../rtl/test/tb_croc_soc.sv
