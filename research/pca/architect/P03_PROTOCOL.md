# PCA P03 protocol: charged-cost trace model and selection regret (PCA:Q-0006)

Records: PCA:I-0003, PCA:D-0004, PCA:Q-0006, PCA:T-0004 (unchanged). Written 2026-12-07 before any P03 code. Not a core gate; no claim about NOVA core hypotheses.

## Question
Does a block size chosen on training activity patterns stay near-optimal on held-out patterns once host dispatch, queue, descriptor, data-movement and message costs are charged, and does a charged adaptive policy (sampling plus re-layout cost) beat the static choice? Answer is for this declared toy machine only.

## Machine and cost model (all integers, cycles; frozen)
Payload 4 MiB = 2^19 words of 8 B; 16 banks; block size G in {64, 256, 1024, 4096, 16384, 65536} B; block j lives in bank j mod 16; descriptor m = 8 B per block.
An activity pattern is a set of changed words. A block is active if it holds at least one changed word. Per active block cost on its bank: c(G) = d + q + ceil(m/beta) + ceil(G/beta) + n, with dispatch d = 20, queue q = 2, beta = 32 B/cycle, result message n = 6. The host injects one event per active block at h = 4 cycles each, serialized. Makespan = max(h * active_blocks, max over banks of the sum of c over that bank's active blocks). Re-layout (changing G at runtime) costs ceil(4 MiB / (beta * 16)) = 8192 cycles. Sampling for the adaptive policy costs s = 2 cycles per sampled word.
Costs are declared model parameters, not measurements of any memory technology. Sensitivity: the run repeats with (d, h) in {(5,1), (20,4), (80,16)} and reports whether conclusions change.

## Executors
Reference `model/trace.py`: discrete per-bank FIFO event simulation, one event at a time, with per-bank clocks. Oracle `tests/oracle_p03.py`: closed form from sorted words and per-bank counts, importing nothing from the reference. They must agree exactly on every pattern, G and parameter set.

## Patterns (deterministic, seeded; splitmix64 as in P02)
Training: random uniform with fraction f in {0.1%, 1%} (4 seeds each) and clustered (runs of 32 words, 1%, 4 seeds). Held-out, never used for selection: random f in {0.01%, 5%, 10%}, clustered runs of 4 and 512 words at 1% and 5%, contiguous 1% and 10%, hotspot (80% of changes in 5% of the address range, f 1%). 4 seeds each; contiguous is deterministic apart from offset.

## Policies
Static: the G minimizing the mean over training patterns of cost(G)/min_G cost; fixed at layout time, no re-layout. Per-pattern best: min_G cost (the regret denominator, ideal). Adaptive: layout starts at the static G; for each pattern the host samples the first 512 changed words in address order, estimates blocks(G) = distinct sample blocks(G) * k / 512 (k = true changed-word count, assumed known to the host, capped at 2^19 / words-per-block), picks the G with the lowest model cost under the evenly-spread assumption (estimated blocks / 16 per bank, same c, h), and pays sampling plus re-layout if it differs from the current G. Patterns repeat R times at the chosen layout: total = sampling + relayout + R * cost(G_chosen) for adaptive; R * cost(static) for static; R in {1, 10, 100}.
Regret = cost(policy G) / cost(best G) on held-out patterns, reported as geometric mean and maximum per pattern family.

## Predictions (before results)
P1 Reference and oracle agree exactly on all runs. P2 Static training choice has max held-out regret >= 1.25 (some held-out family prefers a very different G). P3 Adaptive total beats static in geometric mean at R = 100 and loses at R = 1 (relayout 8192 cycles exceeds one pattern's savings for most patterns). P4 Conclusion P2 survives all three (d, h) settings. P5 8/8 mutants detected by oracle disagreement or hand cases. P6 No G is best for all held-out families (the argmin varies).
Hand cases (computed by hand before code): G=64, one changed word: 1 active block, c = 20+2+1+2+6 = 31, host 4, makespan 31. G=64, 16 words in 16 distinct blocks mapped to the 16 banks: each bank 31, host 64, makespan 64. G=64 contiguous 16 words: 2 blocks, makespan 31 (banks parallel, host 8). G=65536, one word: c = 20+2+1+2048+6 = 2077.

## Acceptance
Exact agreement; hand cases pass; 8 mutants detected; deterministic output (committed JSON equals rerun byte-for-byte); results recorded with negative outcomes. Limits: toy machine, declared costs, no technology claim, single author, no replication.
