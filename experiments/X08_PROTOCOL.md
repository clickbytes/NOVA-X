# X08 protocol: strict six-opcode RTL of ASM-002

Status: written AFTER the first RTL and differential testbench were developed locally, and BEFORE any recorded CI
run or result file. This deviates from "protocol before code" in AGENTS.md; the deviation is disclosed in the report.
Acceptance criteria below were fixed before the first CI run and are not changed afterwards.

## Question
Does a synthesizable RTL core of ASM-002 reproduce the C reference (`native/rel_vm.c`, `rel_step_c`) exactly,
one instruction per step, including all error, terminal and counter semantics?

## Expected outcome and falsifier
Expected: zero divergence. Falsifier: any state difference (pc, status, error, attempts, executed, budget,
cost counters, entity_count, 16 registers, 128 relation cells) after any single step, or any failed formal property.

## Scope (explicit limits)
- Core executes decoded instructions supplied by the environment (`instr`, `prog_count`); bytecode file decoding
  stays in C. Loader-invalid operands are outside the contract; invalid opcode values must fail with BAD_OPCODE.
- Relation cells and entity count are 6 bits (values <= 32); registers 32 bits; counters 64 bits.
- BAD_ENTITY is reachable only from non-reset states (injected via testbench poke) because from reset every
  stored value is <= entity_count; the formal proof asserts this unreachability and the differential extended
  campaign covers it with injected states.
- No performance, area-efficiency, timing or energy claim. Yosys generic `stat` is a structure count only.

## Cases
1. Inherited campaign: seed 20261206, budget 128, 20,000 programs (expected 300,874 comparisons as in C harness).
2. Extended campaign: 200,000 programs, seed 0xA5A5F00D20261206, random budgets 0..39, half with random
   injected states (entity_count 0..32, registers 0..35, cells 0..32), 1/40 instructions replaced, including
   invalid opcodes 0 and 7..11.
3. Terminal idempotence: one extra step after every terminal state, compared to the C model.
4. Mutation power: 8 deliberately broken copies of the RTL; every one must produce divergences.
5. Formal (SymbiYosys, z3, depth 6): invariants R0 == 0, entity_count <= 32, executed <= budget, cost_steps ==
   executed, counter orderings, status/error consistency, register and cell values <= entity_count;
   transition properties: terminal/idle idempotence, exhaustion precedes budget, budget error only when spent,
   runtime errors change only attempts/status/error, one instruction per successful step. Cover goals: HALTED,
   EXHAUSTED, OOM, NULL, BUDGET, BAD_OPCODE, a written relation cell.
6. Generic synthesis: Yosys `synth -flatten` `stat`, reported as is.

## Acceptance
- A: zero divergences in 1, 2, 3; all error kinds except nothing missing in counts (all five seen).
- B: 8/8 mutants detected.
- C: all formal asserts pass and all covers reached; limitation: bounded depth 6, not unbounded induction.
- D: synthesis completes; stat reported without interpretation.
Implementation 1/1 and validation pass only if A-D hold; formal limits stay stated.

## Tool pins
oss-cad-suite 2026-12-06 (Verilator 5.055, Yosys, SBY, z3), ubuntu-26.04 CI.
