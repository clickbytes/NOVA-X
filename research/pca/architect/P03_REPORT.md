# PCA P03 report: charged-cost trace model and selection regret

Date: 2026-12-07. Protocol (frozen before code): [P03_PROTOCOL.md](P03_PROTOCOL.md). Records: PCA:I-0003, PCA:D-0004, PCA:Q-0006. Raw: [results/P03_summary.json](results/P03_summary.json), reproduced by `python3 -m architect p03 --check`.

## Setup
Toy machine (4 MiB, 16 banks, six block sizes), declared integer costs (dispatch, queue, descriptor, data, message, host injection, re-layout, sampling). 12 training and 48 held-out patterns (11 families). Reference = per-bank FIFO event simulation; oracle = closed form. Everything is a declared model, not a measurement.

## Results (default costs d=20, h=4)
- Reference and oracle agree exactly on every pattern, block size and cost set (P1 held); 4 hand cases pass in both.
- Static choice from training = 1 KiB blocks. Held-out regret versus per-pattern best: geometric mean 1.37, maximum 2.64 (random 0.01%, where 64-256 B wins). Other large regrets: random 5% and 10% 1.97 (best 64 KiB), clustered runs of 4 words at 5% 1.62, contiguous 10% 1.52. Families with no regret: clustered 512, hotspot (1.0). P2 held. The best block size varies across families (P6 held).
- The conclusion survives the cost sensitivity sets: static max regret 2.68 (d=5, h=1, static 256 B) and 1.92 (d=80, h=16, static 4 KiB) (P4 held). The training-selected block size itself changes with the costs.
- Adaptive policy (sample 512 words, estimate, re-layout if different), geometric mean total cost relative to per-pattern best: R=1 5.89, R=10 1.87, R=100 1.23; static is 1.37 at every R. So adaptive loses clearly for single use and wins only when a pattern repeats on the order of 100 times (P3 held; the crossover lies between R=10 and R=100 and was not located more finely). For some families (clustered 512, hotspot) adaptive stays worse than static even at R=100 (2.09 and 1.47), because the sample estimator misjudges clustered layouts.
- Mutants: 8/8 detected. Disclosure: the first run had 7/8 because the planned mutant "floor instead of ceil in the data cost" is equivalent on this grid (every block size is a multiple of 32 B); it was replaced by "host injection cost set to 1" and the campaign rerun. The replacement was chosen after seeing the equivalence, before seeing any other change in results.

## What this means and does not mean
Static block-size choice does not generalise across activity patterns in this model even after charging costs, so the 1.7x P01 regret does not disappear; it grows to 2.6x at the worst family. Re-layout cost makes runtime adaptation unattractive unless layouts persist across many repetitions. This holds only for the declared costs and patterns; no memory technology, energy, bandwidth contention, queue stalls or timing overlap is modelled, the adaptive estimator is a simple choice that was not tuned, and held-out patterns are synthetic. Single author, no replication.

## Next
PCA:Q-0006 partially answered. Open: queue-stall and pipelined-overlap model, a better estimator, real access traces (needs a pinned source), WAIT/WAKE (T-0003), P04 combined selector.
