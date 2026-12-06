#!/bin/bash
# X11: map each design to sky130_fd_sc_hd with Yosys/ABC at two delay targets. Usage: x11_flow.sh path/to/lib outdir
set -euf
DU="-dont_use sky130_fd_sc_hd__lpflow_* -dont_use sky130_fd_sc_hd__probe_p_8 -dont_use sky130_fd_sc_hd__probec_p_8"  # ORFS sky130hd DONT_USE_CELLS (low-power-domain and probe cells)
LIB=$(realpath "$1"); OUT=$2; mkdir -p "$OUT"
PICO_COMMON="chparam -set ENABLE_COUNTERS 0 -set ENABLE_COUNTERS64 0 -set ENABLE_IRQ 0"
declare -A SRC CFG TOP
SRC[rel_core]="rel_core.v";            TOP[rel_core]=rel_core; CFG[rel_core]=""
SRC[gre]="gre.v";                       TOP[gre]=gre;           CFG[gre]=""
SRC[pico_fast]="third_party/picorv32.v"; TOP[pico_fast]=picorv32; CFG[pico_fast]="$PICO_COMMON -set ENABLE_FAST_MUL 1 -set BARREL_SHIFTER 1 picorv32;"
SRC[pico_small]="third_party/picorv32.v"; TOP[pico_small]=picorv32; CFG[pico_small]="$PICO_COMMON -set ENABLE_MUL 1 picorv32;"
for d in rel_core gre pico_fast pico_small; do
  for T in 4000 10000; do
    yosys -p "read_verilog ${SRC[$d]}; ${CFG[$d]} synth -top ${TOP[$d]} -flatten; dfflibmap -liberty $LIB $DU; abc -liberty $LIB $DU -D $T -script +strash;&get,-n;&fraig,-x;&put;scorr;dc2;dretime;strash;&get,-n;&dch,-f;&nf,{D};&put;topo;stime,-p; opt_clean; tee -o $OUT/${d}_T$T.stat stat -liberty $LIB" > "$OUT/${d}_T$T.log" 2>&1 || { echo "FAILED $d $T"; tail -5 "$OUT/${d}_T$T.log"; exit 1; }
    echo "$d T=$T ok"
  done
done
