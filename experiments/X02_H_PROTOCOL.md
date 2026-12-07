# X02-H protocol: Hopcroft partition refinement versus Moore (literature gap from the 2026-12-07 audit)

Frozen before any X02-H code or run. Side path; no core gate and no denominator change. The audit ([LITERATURE_AUDIT_0.1.md](../research/pca/LITERATURE_AUDIT_0.1.md)) noted that X02-opt's Q2 used Moore's method and did not compare with Hopcroft's O(k n log n) algorithm (excerpt-level source; exact constants not checked against the 1971 paper). X02 and X02-opt are not edited.

## Question
Does Hopcroft minimization produce the same partition as the X02-opt Moore minimizer, and does it remove the setup cost on inputs where Moore needs many rounds? Query-time behaviour is unaffected because the minimal machine is the same; this study is about setup only.

## Candidates
M: X02-opt `Minimal` (imported unchanged; Moore). H: Hopcroft partition refinement with inverse transitions and smaller-half splitting, written independently in this file. Both produce a partition; classes are compared as set partitions (renumbering ignored), and H's partition is fed through the same minimal-machine construction only for the oracle comparison.

## Correctness (independent oracle)
Brute-force oracle: two states are equivalent iff their observation traces agree for all words of length < n (n states), computed by explicit enumeration on machines with n <= 5, 2 symbols, binary observations: all total machines with n = 1, 2, 3 and 3000 seeded random machines with n = 4, 5 (splitmix64, seed 20261206). Also 400 random machines n = 6..40 with 2-4 symbols, compared M versus H only. Both M and H must equal the oracle where it exists and each other everywhere.

## Workloads (setup time and Moore round count, median of 5)
S1 ring n = 4096, redundant (X02-opt W1); S2 unique ring n = 4096 (W3); S3 chain n = 2048: state i goes to i+1 on both symbols (last state loops), observation 1 only on the last state, so Moore needs about n rounds; S4 random machine n = 4096, 4 symbols, 2 observations (seed 20261206).

## Predictions
P1 H equals M and equals the oracle on every correctness case. P2 On S1 and S2 the median setup times of H and M are within a factor of 3 of each other (both converge in few rounds). P3 On S3, M needs at least 1000 rounds and H's setup is at least 5x faster than M's. P4 On S4 the ratio H/M setup time is within 0.2-5 (no strong structure either way). P5 Mutation: 5 H mutants (no smaller-half choice but processing both halves is NOT a mutant since it stays correct; mutants are: omit splitting by observation initially, drop one symbol's inverse edges, off-by-one in block bookkeeping, never re-add a split block to the worklist, treat observation classes as one block) are all detected by the oracle cases.

## Acceptance
Correctness cases pass, mutants detected, predictions reported with failures stated, conclusion limited to these workloads. Limits: Python timing on a shared runner; one hand-written Hopcroft that may be slower than optimized implementations; no Paige-Tarjan or other algorithm; setup only; no hardware or energy claim.
