# X02-opt report: matched-validation amortisation follow-up

Date: 2026-12-07. Protocol with predictions: [X02_OPT_PROTOCOL.md](X02_OPT_PROTOCOL.md), committed before code. CI run 47720349394. Raw: [results/X02_OPT.json](results/X02_OPT.json). X02 is unchanged.

## Correctness
1,137,990 exhaustive and random trace comparisons (all 3-state machines, 400 random 6-state machines, words up to length 3 and 5): the matched-validation direct interpreter, the persistent minimal machine (Q2) and the cached minimal machine (Q3) match the
brute-force traces with 0 mismatches; 7 invalid-input controls rejected by every variant.

## Timing (median of 5, 4096 queries, ms; CI) and ratio to the matched direct baseline D1
| Workload | D0 unchecked | D1 matched | Q1 layered (X02) | Q2 minimal | Q3 cached | Q2/D1 | Q3/D1 | classes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| W1 X02 queries | 1.26 | 2.05 | 2.52 | 2.02 | 1.76 | 0.988 | 0.862 | 2 |
| W2 random queries | 1.26 | 2.03 | 2.48 | 1.97 | 1.84 | 0.968 | 0.906 | 2 |
| W3 unique ring (control) | 1.21 | 2.02 | 2.78 | 2.03 | 2.70 | 1.003 | 1.337 | 4096 |

Setup: Q1 9.8 ms (W1), Q2 1.3 ms. Break-even against D1: Q1 never; Q2 223,966 queries (W1) and 83,538 (W2); Q3 19,119 and 28,004. Q2 has no break-even on W3.

## Predictions
- P1 (Q2 not slower than D1 on W1 and W2, setup amortised within 4096 queries): the ratio clause held in CI (0.988, 0.968) but not in the local run (0.925 / 1.132 in an earlier local run of the same code); the amortisation clause FAILED: break-even needs 83,538 to 223,966 queries.
- P2 (Q3 at least 3x faster than D1 on W1): FAILED. Q3 is 1.16x faster; building the (class, word) key and the dictionary lookup cost about as much as eight table steps.
- P3 (no gain over 10% on the unique-ring control): held (Q2 1.003, Q3 1.337).
- P4 (Q1 slower than D1 on W1): held (1.23x), so the X02 slowdown is not only a validation artefact.

## Interpretation
Matched validation accounts for 38% of the direct interpreter's time (D0 vs D1), so X02's 2.2x penalty was largely a fairness gap: against the matched baseline the layered quotient is 1.2x slower, not 2.2x. A persistent minimal machine closes that gap to about parity but does not beat the matched baseline by more than 3% on the redundant ring, and the
control (no redundancy, same code path) shows the same 1.00 ratio, so the quotient itself adds no measurable speed in Python here. Result caching gives at most 14% on repeated-class workloads and loses on the control. The finite-quotient mechanism remains correct (X02) and its size reduction is real (4096 states to 2 classes), but no speed
advantage was found in this interpreter; a benefit, if any, would be memory/state size or a different cost model.

## Limits
Python on a shared runner; one machine family; unoptimised Moore refinement; the local and CI runs disagreed on P1's ratio clause, so differences below about 10% are within noise. Q3 gains depend on workload redundancy.

## Status effect
No gate count changes. X02's performance hypothesis stays not supported; the remaining possible value of REL-QUOTIENT is capacity (class count), not execution time.
