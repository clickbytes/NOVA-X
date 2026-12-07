# PCA P04 report: calibrated combined selector (negative result)

Date: 2026-12-07. Protocol (frozen before code): [P04_PROTOCOL.md](P04_PROTOCOL.md). Records: PCA:I-0004, PCA:D-0005, PCA:Q-0006. Raw: [results/P04_summary.json](results/P04_summary.json), `python3 -m architect p04 --check` (reproduces the committed file byte for byte; prediction failures do not fail the check because they are results).

## Results (default costs; same patterns and charging as P03)
Geometric mean of total cost relative to the per-pattern best, over 48 held-out patterns:
| R | Static (1 KiB) | P03 estimator | P04 selector S1 |
|---|---|---|---|
| 1 | 1.37 | 5.89 | 8.87 |
| 10 | 1.37 | 1.87 | 3.01 |
| 100 | 1.37 | 1.23 | 2.11 |

Predictions: P1 held (the chosen block size costs exactly what the independent P03 oracle says). **P2 failed**: S1 does not beat static at R=100 (2.11 vs 1.37). **P3 failed**: S1 does not beat the model estimator (2.11 vs 1.23). P4 held (S1 loses to static at R=1). P5 held (held-out maximum selector regret 6.06 on contiguous 10%, versus 1.0 for the families inside the training range such as random 5% and 10%). P6 held after the corrections below.
Cost sensitivity: S1 also loses at R=100 in the other two cost sets (1.81 vs static 1.62; 2.76 vs 1.41). Maximum regret 4.7 and 21.8.

Why: the 12-row table contains three feature clusters (random, random sparse, clustered 32). Nearest-neighbour maps contiguous and long-run families onto the clustered label (256 B) although their best block is 1-16 KiB, and a sample-based mean run is blind to cache of structure beyond 512 words. With so little calibration data the selector cannot extrapolate; the model-based estimator, which has no training dependence, generalises better. This is consistent with the X07 finding that calibrated selection wins only inside the catalog it was calibrated on.

## Corrections and disclosures
- My frozen hand case for the sample {0,1,2,10,11} said 3 runs; the sample has 2 runs (mean 5/2, scaled log 10). The hand value was my arithmetic error; the test uses the correct value. The protocol text is left unchanged (append-only).
- A hand case for a negative scaled logarithm exposed a real implementation bug (the formula was off by one for exact powers of two). It is unreachable by the study (all features are >= 0) and was fixed.
- Mutant M5 (ignore the second feature) survived the first hand set; a seventh hand case was added, then 5/5 detected. Hand cases are the only mutation oracle here; the end-to-end effect of mutants on results was not measured.

## Limits
Toy machine, declared costs, 12 calibration patterns, one selector design (1-NN) with no tuning; a richer selector, more calibration data or a hybrid with the estimator is untested. No technology claim, single author, no replication.

## Next
P05 (memory-bank RTL) and a decision on continuing the PCA track.
