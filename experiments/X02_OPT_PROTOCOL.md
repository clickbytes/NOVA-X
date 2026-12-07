# X02-opt protocol: matched-validation amortisation follow-up to X02

Frozen before any X02-opt code or run. X02 reported correctness but a negative performance result: the layered quotient executed 2.21x slower than the direct interpreter with no positive break-even, and noted the
comparison was unfair because the candidate validates inputs while the direct interpreter does not. X02 itself is not edited.

## Variants (all executed on the X02 ring workload and on a control)
- D0: X02 unchecked direct interpreter (reference for continuity).
- D1: direct interpreter with the same per-query validation as the quotient (state range, symbol range per step). This is the matched baseline.
- Q1: X02 layered quotient (imported unchanged).
- Q2: persistent minimal machine: Moore partition refinement to a fixpoint (classes keyed by observation and the class tuple of successors), single table, same validation. Exact for words of any length.
- Q3: Q2 plus a result cache keyed by (class, word). Legitimate only where queries repeat in class; reported separately and labelled as exploiting workload redundancy.

## Workloads
W1: X02 workload: redundant ring n=4096 (observation = parity, both actions shift by 1 or 2), 4096 queries (state i, 8 symbols from the bits of i), five repetitions, median.
W2: 4096 random (state, 8-symbol word) queries on the same ring, seed 20261206 (splitmix64).
W3 (negative control): unique ring n=4096 (observation = state), same W1 queries; no redundancy exists, so no quotient benefit is expected.
Setup (compile) time is measured separately and break-even queries against D1 are reported.

## Correctness
Exhaustive: all total machines with n=1,2,3 states, 2 symbols, binary observations (as X02), all words of length <= 3, Q2 and Q3 traces equal the brute-force direct traces. Random: 400 machines (n=6, 3 symbols, random observations), words of length <= 5. Invalid input
(state out of range, symbol out of range) rejected by D1, Q1, Q2, Q3 alike.

## Predictions (written before running)
P1: Q2 is not slower than D1 per query on W1 and W2 (positive break-even exists, setup amortised within 4096 queries).
P2: Q3 is at least 3x faster than D1 on W1 (512 distinct (class, word) pairs for 4096 queries).
P3: On W3 neither Q2 nor Q3 is faster than D1 by more than 10 percent.
P4: Q1 stays slower than D1 on W1 (the X02 negative result is not caused by validation alone).

## Acceptance
All correctness cases pass, controls and predictions are reported with failures stated; conclusion limited to these workloads. No gate count changes.

## Limits (frozen)
Python timing on a shared runner; one machine family; Q2 minimisation cost is O(n k iterations) not optimised (Hopcroft not used); no hardware or energy claim; Q3's gain is workload-redundancy, not an architecture result.
