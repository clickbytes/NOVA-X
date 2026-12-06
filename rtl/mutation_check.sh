#!/bin/bash
# X08: each deliberately broken copy of rel_core.v must be caught by the differential testbench.
# Run from rtl/ with verilator, python3 and a C compiler on PATH (after `make diff` built build/rel_vm.o).
set -u
rc=0
mutants=$(python3 - <<'PY'
import json
M = {
 "M1_r0_writable_by_copy": ("if (ia != 4'd0) regs[ia] <= reg_b;", "regs[ia] <= reg_b;"),
 "M2_budget_before_exhaustion": ("if (pc >= prog_count) begin\n                status <= EXHAUSTED;\n            end else if (executed >= budget) begin",
                                 "if (executed >= budget) begin\n                status <= FAILED; error <= E_BUDGET;\n            end else if (pc >= prog_count) begin\n                status <= EXHAUSTED;\n            end else if (1'b0) begin"),
 "M3_set_checks_entity_before_null": ("if (reg_a == 32'd0) begin\n                            status <= FAILED; error <= E_NULL;", "if (reg_a > ec) begin\n                            status <= FAILED; error <= E_NULL;"),
 "M4_halt_not_counted": ("status <= HALTED;\n                        pc <= pc + 32'd1; executed <= executed + 64'd1;", "status <= HALTED;\n                        pc <= pc + 32'd1;"),
 "M5_get_no_search_count": ("searches <= searches + 64'd1;\n                            pc <= pc + 32'd1; executed <= executed + 64'd1; cost_steps <= cost_steps + 64'd1;\n                        end\n                    end\n                    32'd3:", "pc <= pc + 32'd1; executed <= executed + 64'd1; cost_steps <= cost_steps + 64'd1;\n                        end\n                    end\n                    32'd3:"),
 "M6_oom_off_by_one": ("entity_count >= 6'd32", "entity_count > 6'd32"),
 "M7_jeq_inverted": ("(reg_a == reg_b) ? fc", "(reg_a != reg_b) ? fc"),
 "M8_get_reads_after_write_slot": ("wire [4:0]  get_slot = reg_b[4:0] - 5'd1;", "wire [4:0]  get_slot = reg_b[4:0];"),
}
print(json.dumps(M))
PY
)
for name in $(echo "$mutants" | python3 -c "import json,sys; print(' '.join(json.load(sys.stdin)))"); do
  d=build/mut_$name; rm -rf "$d"; mkdir -p "$d"
  MUT="$mutants" NAME="$name" python3 - <<'PY'
import json, os
old, new = json.loads(os.environ["MUT"])[os.environ["NAME"]]
s = open("rel_core.v").read()
assert s.count(old) == 1, "pattern must match exactly once: " + os.environ["NAME"]
open("build/mut_%s/rel_core.v" % os.environ["NAME"], "w").write(s.replace(old, new))
PY
  [ $? -eq 0 ] || { echo "$name: MUTATION NOT APPLIED"; rc=1; continue; }
  verilator --cc --exe --build -O1 -Wno-fatal --Mdir "$d/obj" -CFLAGS "-I$(pwd)/../native -std=gnu++17" \
    -LDFLAGS "$(pwd)/build/rel_vm.o" "$d/rel_core.v" tb/tb_diff.cpp -o tb_mut >/dev/null 2>&1 || { echo "$name: BUILD FAILED"; rc=1; continue; }
  out=$("$d/obj/tb_mut" --campaign 2000 --extended 20000 2>&1); n=$(echo "$out" | grep -o '"divergences": [0-9]*' | grep -o '[0-9]*$')
  if [ "${n:-0}" -gt 0 ]; then echo "$name: detected ($n divergences)"; else echo "$name: NOT DETECTED"; rc=1; fi
done
exit $rc
