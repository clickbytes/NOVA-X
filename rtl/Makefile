# X08 RTL checks. Requires Verilator (and Yosys/SBY for synth and formal). Run from this directory.
VERILATOR ?= verilator
YOSYS ?= yosys
SBY ?= sby
CC ?= cc
BUILD := build

.PHONY: diff synth formal clean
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
