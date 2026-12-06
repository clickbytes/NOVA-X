#!/bin/bash
# X09: broken copies of gre.v must produce wrong results in the testbench. Run from rtl/ after `make x09`.
set -u; rc=0
python3 - <<'PY'
import json
M = {
 "G1_skip_last_nonzero": ("S_CHK: st <= (k == kend) ? S_WY : S_COL;", "S_CHK: st <= (k + 32'd1 >= kend) ? S_WY : S_COL;"),
 "G2_acc_not_reset": ("kend <= mem_rdata; acc <= 32'd0; st <= S_CHK;", "kend <= mem_rdata; st <= S_CHK;"),
 "G3_x_indexed_by_k": ("S_X:   mem_addr = b_x + (colv << 2);", "S_X:   mem_addr = b_x + (k << 2);"),
 "G4_write_wrong_row": ("S_WY:  mem_addr = b_y + (row << 2);", "S_WY:  mem_addr = b_y + ((row + 32'd1) << 2);"),
 "G5_add_instead_of_mul": ("acc <= acc + wv * mem_rdata;", "acc <= acc + wv + mem_rdata;"),
 "G6_rowptr_off_by_one": ("S_RP:  mem_addr = b_rowptr + ((row + 32'd1) << 2);", "S_RP:  mem_addr = b_rowptr + (row << 2);"),
}
json.dump(M, open("build/x09_mutants.json", "w"))
PY
for name in $(python3 -c "import json; print(' '.join(json.load(open('build/x09_mutants.json'))))"); do
  d=build/x09_$name; rm -rf "$d"; mkdir -p "$d"
  NAME="$name" python3 - <<'PY' || { echo "$name: MUTATION NOT APPLIED"; rc=1; continue; }
import json, os
old, new = json.load(open("build/x09_mutants.json"))[os.environ["NAME"]]
s = open("gre.v").read(); assert s.count(old) == 1, "pattern"
open("build/x09_%s/gre.v" % os.environ["NAME"], "w").write(s.replace(old, new))
PY
  verilator --cc --exe --build -O1 -Wno-fatal --Mdir "$d/obj" -CFLAGS "-std=gnu++17 -Itb" "$d/gre.v" third_party/picorv32.v x09_top.v tb/tb_x09.cpp --top-module x09_top -o tb_mut >/dev/null 2>&1 || { echo "$name: BUILD FAILED"; rc=1; continue; }
  out=$("$d/obj/tb_mut" --per-family 10 2>&1); w=$(echo "$out" | grep -o '"wrong_results": {"gre": [0-9]*' | grep -o '[0-9]*$'); u=$(echo "$out" | grep -o '"unfinished": {"gre": [0-9]*' | grep -o '[0-9]*$')
  if [ "${w:-0}" -gt 0 ] || [ "${u:-0}" -gt 0 ]; then echo "$name: detected (wrong=$w unfinished=$u of 50 matrices)"; else echo "$name: NOT DETECTED"; rc=1; fi
done
exit $rc
