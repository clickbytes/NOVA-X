#!/usr/bin/env bash
# PCA P05: build, differential test, 8 mutants, yosys stat. Needs verilator and yosys on PATH. Usage: bash run_p05.sh [outdir]
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; OUT="${1:-$HERE/build}"; mkdir -p "$OUT"
build() { # $1 verilog file, $2 dir
  rm -rf "$2"; mkdir -p "$2"
  verilator --cc --exe --build -O2 -Wno-fatal --Mdir "$2" -CFLAGS "-std=gnu++17" "$1" "$HERE/tb/tb_bank.cpp" --top-module bank_exec -o tb_bank >"$2/log.txt" 2>&1
}
build "$HERE/bank_exec.v" "$OUT/base"
python3 "$HERE/bank_diff.py" "$OUT/base/tb_bank" 20000 | tee "$OUT/P05_diff.json"
yosys -q -p "read_verilog $HERE/bank_exec.v; synth -top bank_exec -flatten; tee -o $OUT/P05_synth_stat.txt stat"
grep -E "Number of cells|\$_DFF|DFF" "$OUT/P05_synth_stat.txt" | head -8 || true
python3 - "$HERE" "$OUT" <<'PY'
import subprocess, sys, os
here, out = sys.argv[1], sys.argv[2]
src = open(os.path.join(here, "bank_exec.v")).read()
M = [("M1_budget_ge", "{2'b00, pc} + 7'd1 > bud", "{2'b00, pc} + 7'd1 >= bud"),
     ("M2_commit_drops_writes", "3'd0: finish(3'd0, steps + 8'd1, work, wrote);", "3'd0: finish(3'd0, steps + 8'd1, orig, wrote);"),
     ("M3_read_range_off_by_one", "3'd1: if (f2 >= 4'd8)", "3'd1: if (f2 > 4'd8)"),
     ("M4_wrote_not_set", "work[{f1[2:0], 5'b00000} +: 32] <= vs; wrote <= 1'b1;", "work[{f1[2:0], 5'b00000} +: 32] <= vs;"),
     ("M5_add_is_sub", "wire [31:0] add_s = va + vb;", "wire [31:0] add_s = va - vb;"),
     ("M6_cmp_ge", "{1'b0, va > vb}", "{1'b0, va >= vb}"),
     ("M7_budget_abort_keeps_work", "finish(3'd1, steps, orig, wrote)", "finish(3'd1, steps, work, wrote)"),
     ("M8_payload_ignored", "r0 <= payload;", "r0 <= 32'd0;")]
res = []
for name, old, new in M:
    assert src.count(old) == 1, name
    d = os.path.join(out, name); os.makedirs(d, exist_ok=True)
    v = os.path.join(d, "bank_exec.v"); open(v, "w").write(src.replace(old, new))
    subprocess.run(["verilator", "--cc", "--exe", "--build", "-O2", "-Wno-fatal", "--Mdir", d + "/o", "-CFLAGS", "-std=gnu++17", v, os.path.join(here, "tb", "tb_bank.cpp"), "--top-module", "bank_exec", "-o", "tb_bank"], capture_output=True, check=True)
    r = subprocess.run(["python3", os.path.join(here, "bank_diff.py"), d + "/o/tb_bank", "3000"], capture_output=True, text=True)
    res.append((name, r.returncode != 0)); print(name, "DETECTED" if r.returncode != 0 else "SURVIVED")
print("mutants detected: %d/%d" % (sum(x for _, x in res), len(res)))
open(os.path.join(out, "P05_mutants.txt"), "w").write("\n".join("%s %s" % (n, "DETECTED" if x else "SURVIVED") for n, x in res) + "\nmutants detected: %d/%d\n" % (sum(x for _, x in res), len(res)))
sys.exit(0 if all(x for _, x in res) else 1)
PY
