# PCA P04 protocol: calibrated combined selector (PCA:Q-0006 continued)

Records: PCA:I-0004, PCA:D-0005. Written 2026-12-07 before any P04 code. Reuses the frozen P03 machine, costs, patterns, seeds and policies unchanged (P03_PROTOCOL.md); nothing from P03 is retuned. Not a core gate.

## Question
Does a selector calibrated on the 12 training patterns, using cheap sample features, beat the static choice and the P03 model-estimator when charged for sampling and re-layout, and where does it fail?

## Selector S1 (frozen)
Features from the first 512 changed words in address order (the same sample the P03 adaptive policy pays for) and the known changed count k: x1 = log2(k) and x2 = log2(mean run), where mean run = sample size / number of maximal runs of consecutive word indices in the sample (k counted exactly; if the sample has fewer than 512 words it is all words). Calibration table: for each training pattern, its features and its cost-minimizing block size on the default costs (d=20, h=4). Choice: block size of the nearest training pattern in squared Euclidean distance on (x1, x2); ties to the smaller block size (then smaller table index). Costs charged exactly as for the P03 adaptive policy: 1,024 sampling cycles plus 8,192 re-layout if the choice differs from the static block size, plus R times the pattern cost. R in {1, 10, 100}. Compared with static (P03) and the P03 model-estimator adaptive policy, by geometric mean over held-out patterns of total cost relative to the per-pattern best, per family and overall. Cost sensitivity: the table is rebuilt for each of the three P03 cost sets, using that set's costs for labels.

## Predictions
P1 Selector choices are deterministic and the cost of the chosen block size reported in the result equals the independent P03 oracle's cost (exact). P2 S1 beats static in overall geometric mean at R=100 on the default costs. P3 S1 beats the P03 model-estimator in overall geometric mean at R=100. P4 S1 loses to static in overall geometric mean at R=1 (overhead 9,216 cycles dominates). P5 S1 has at least one held-out family with maximum regret (cost of its choice versus best, without overhead) >= 1.5, among families outside the training feature range (random 5%, random 10%, contiguous 10%). P6 Hand cases and 5/5 mutants detected.
Hand cases (by hand before code): features of sample {0,1,2,10,11}: runs 3, mean run 5/3, so x2 = log2(5/3); sample {0..511}: one run, mean 512; calibration with a single training row returns that row's label; tie between two table rows at equal distance returns the smaller block size.

## Acceptance
Hand cases, exact oracle agreement on chosen-block costs, mutants, byte-identical committed JSON, negative outcomes reported. Limits: toy model, small calibration set (12 patterns), single author, no replication, no technology claim.
