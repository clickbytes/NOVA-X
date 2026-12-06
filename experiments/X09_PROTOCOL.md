# X09 protocol: hybrid gather-reduce engine vs matched conventional core

Status: written AFTER the first local run of the engine and testbench (results were seen before this text). Therefore
no preregistered predictions exist for X09, and nothing below is reported as a prediction that held or failed.
Acceptance criteria are fixed here before the first CI run. This is a larger deviation than X08; it is disclosed again in the report.

## Decision D3 (trace evidence)
`experiments/x09_trace.py` takes the operation counters of the four X04 URF kernel families (BFS step, GEMM, stencil,
pair force; fixed sizes, seed 20261206). Observed per tuple: 1-2 loads, 0-2 primitive ops, exactly 1 reduction;
loads are 40-49% of counted events. The counters exclude index loads of CSR/affine domains, so true memory traffic per
tuple is higher. Decision: build an iterator + gather + multiply-accumulate-reduce engine (sparse row dot-products,
`y[i] = sum_k w[k] * x[col[k]]`). The guard variant is not built. This kernel is a CSR matrix-vector product
covering the stencil (tridiagonal), GEMM rows (dense rows), BFS-like sum steps (0/1 weights) and the sparse random case.
No claim about the other X04 kernels (pair force with subtraction/constant) or about floating point: arithmetic is uint32 modulo 2^32.

## Question
Under an identical memory interface, how many cycles does a fixed iterate/gather/reduce engine need compared with a
conventional core running the same loop, and is its result bit-exact?

## Baseline (matched conventional architecture)
PicoRV32 (YosysHQ, commit ef203c2b0a3fb793280f5114941416c425c5b461, ISC, sha256 of picorv32.v in report), unified 32-bit memory.
Two configurations: fast (ENABLE_FAST_MUL, BARREL_SHIFTER) and small (serial ENABLE_MUL). The loop is a hand-written
RV32IM program (pointer-increment form, 10 instructions per nonzero) assembled by `rtl/asm_rv32.py`; no compiler was
available, so it is not compiler output. Instruction fetch uses the same bus as data. Both designs and the engine share the bus model:
valid/ready, ready one cycle after valid, one non-pipelined access at a time, zero other wait states.
Engine descriptor setup is charged as 6 cycles; Pico parameter loading is part of its measured program.

## Cases
500 matrices: 5 families x 100 (random sparse, tridiagonal stencil, dense rows, boolean graph step, edge cases with
empty rows/repeated columns/n=1), seed 20261206^9, full 32-bit random values. Oracle: C++ loops in the testbench,
independent of both RTL designs and of the assembled program.

## Metrics (reported separately, no composite score)
Correctness (all three designs must match oracle), cycles per family and in total, bus transfers (data vs instruction
fetch), generic Yosys cell and flip-flop counts. No timing/frequency/energy/area claim.

## Falsifier and acceptance
Falsifier: engine cycles >= the PicoRV32 fast configuration in total, or any wrong result. Acceptance:
A: zero wrong or unfinished runs for engine and both cores; B: 6/6 engine mutants cause wrong results; C: the
result table, transfer split and synthesis counts are reported without a speed claim beyond the matched bus; D: a bus lower
bound analysis states what part of any advantage is only the removal of instruction fetch.

## Known limits (frozen)
Fixed-function engine for one kernel; not the full REL machine and not the guard engine. No formal proof for the engine
(differential testing against an oracle only). The bus model is a convention, not a measured SRAM. A Harvard conventional core
or a pipelined bus is a different comparison and is not measured. Pico CPI is dominated by multi-cycle execution
and instruction fetch on this unified bus.
