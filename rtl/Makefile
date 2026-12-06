# X08 RTL checks. Requires Verilator (and Yosys/SBY for synth and formal). Run from this directory.
VERILATOR ?= verilator
YOSYS ?= yosys
SBY ?= sby
CC ?= cc
BUILD := build

.PHONY: diff synth formal clean x09 x09-harvard x09-synth
diff:
	mkdir -p $(BUILD)
	$(CC) -O2 -std=c17 -c -o $(BUILD)/rel_vm.o ../native/rel_vm.c
	$(VERILATOR) --cc --exe --build -O2 -Wall -Wno-fatal --Mdir $(BUILD)/obj -CFLAGS "-I$(abspath ../native) -std=gnu++17" \
	  -LDFLAGS "$(abspath $(BUILD))/rel_vm.o" rel_core.v tb/tb_diff.cpp -o tb_diff
	./$(BUILD)/obj/tb_diff

synth:
	$(YOSYS) -q -p "read_verilog rel_core.v; synth -top rel_core -flatten; tee -o $(BUILD)/synth_stat.txt stat" 

formal:
	$(SBY) -f rel_core.sby

clean:
	rm -rf $(BUILD)

.PHONY: x09
x09:
	mkdir -p $(BUILD)
	python3 asm_rv32.py tb/spmv_rv32.h
	$(VERILATOR) --cc --exe --build -O2 -Wno-fatal --Mdir $(BUILD)/x09 -CFLAGS "-std=gnu++17 -Itb" gre.v third_party/picorv32.v x09_top.v tb/tb_x09.cpp --top-module x09_top -o tb_x09
	./$(BUILD)/x09/tb_x09

x09-harvard: x09
	./$(BUILD)/x09/tb_x09 --harvard

x09-synth:
	mkdir -p $(BUILD)
	$(YOSYS) -q -p "read_verilog gre.v; synth -top gre -flatten; tee -o $(BUILD)/synth_gre.txt stat"
	$(YOSYS) -q -p "read_verilog third_party/picorv32.v; chparam -set ENABLE_COUNTERS 0 -set ENABLE_COUNTERS64 0 -set ENABLE_FAST_MUL 1 -set BARREL_SHIFTER 1 -set ENABLE_IRQ 0 picorv32; synth -top picorv32 -flatten; tee -o $(BUILD)/synth_pico_fast.txt stat"
	$(YOSYS) -q -p "read_verilog third_party/picorv32.v; chparam -set ENABLE_COUNTERS 0 -set ENABLE_COUNTERS64 0 -set ENABLE_MUL 1 -set ENABLE_IRQ 0 picorv32; synth -top picorv32 -flatten; tee -o $(BUILD)/synth_pico_small.txt stat"
