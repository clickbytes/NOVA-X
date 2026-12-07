# PCA P05 protocol: single-block microcode executor in RTL (subset of pca-microcode-0.1)

Records: PCA:I-0005, PCA:D-0006. Written 2026-12-07 before any RTL. Not a core gate. Not a memory-technology design: it is a digital executor for one block, in the same RTL tooling as X08.

## Scope
Subset profile `pca-microcode-0.1-sub1`: operations READ_LOCAL, WRITE_LOCAL, ADD, CMP, END; one block of 8 x 32-bit words, 4 registers, program of 1-16 operations, per-block step budget 1-64 (7-bit port), one event per run, staged writes with atomic commit. Excluded (not implemented, rejected by the generator): LINK_READ, REDUCE, NOTIFY, queue, ownership, fabric, multi-block, cycle limit. Load-time validation stays with the host as in P02; the RTL assumes register fields are valid and treats a word index >= 8 as a runtime E-RANGE.
Interface: `start` loads payload (register 0), words, program, length, budget; the unit runs one operation per clock; `done` with `outcome` 0 COMMIT, 1 E-BUDGET, 2 E-NO-END, 3 E-RANGE, plus `words_out`, `wrote`, `steps`.

## Method
Differential test of the Verilated RTL against the P02 reference executor (`simulator/microcode.py`, already cross-checked with an independent oracle) on seeded random vectors (seed 20261208): 20,000 vectors, programs of 1-16 operations, 85% ending in END, budgets 1-16 so budget aborts are common, words including 0xFFFFFFFF edge values. Compared per vector: outcome (and error code mapping), the 8 words, version (1 only if committed and a word was written), and the step count. Yosys generic synthesis `stat` report. Mutation: 8 RTL mutants, detected by any mismatch. Forced-coverage hand vectors: each outcome and wrap, CMP 0/1/2.

## Predictions
P1 zero mismatches on 20,000 vectors. P2 the campaign reaches all four outcomes, each at least 5% of vectors. P3 8/8 mutants detected. P4 synthesized size is dominated by the register arrays (work words, program decode and 32-bit adder add little): flip-flop count between 300 and 700 (8x32 work + 4x32 regs + 256 program/words input hold if registered + counters).
Hand cases: program {END}, budget 1 -> COMMIT, steps 1; program {ADD}, no END, length 1, budget 5 -> E-NO-END, steps 1; budget 1 with {ADD, END} -> E-BUDGET, steps 1; READ_LOCAL word 8 -> E-RANGE, steps 1.

## Limits
Single block, subset only, no timing closure, no memory array, no formal proof, no area claim beyond a generic-cell count, single author.
