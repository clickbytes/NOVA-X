# X02-H report: Hopcroft versus Moore partition refinement

Date: 2026-12-07. Protocol (frozen before code): [X02_H_PROTOCOL.md](X02_H_PROTOCOL.md). Code: `experiments/x02_h.py`. Raw: `experiments/results/X02_H.json` (timing fields vary by machine). Side path; no core gate changes.

## Results
- **Correctness (P1 held):** Hopcroft (written independently of the Moore code) gives the same partition as the brute-force oracle on all 9,298 cases (all total 2-symbol binary-observation machines with n = 1-3, 3,000 random machines with n = 4-5, and 400 random machines n = 6-40 compared with Moore only), and the same partition as Moore on all four timing workloads.
- **Mutants (P5 held, 5/5):** all detected. Mutant M3 (new split part not queued when the parent is already queued) was caught by only 2 of the 9,298 cases, so the case set is weak against that kind of worklist bug.
- **Setup time, median of 5 (default run on the local Windows machine):**

| Workload | Classes | Moore rounds | Moore ms | Hopcroft ms | Hopcroft / Moore |
|---|---|---|---|---|---|
| S1 redundant ring 4096 | 2 | 1 | 2.35 | 2.35 | 1.00 |
| S2 unique ring 4096 | 4096 | 1 | 4.94 | 8.38 | 1.70 |
| S3 chain 2048 | 2048 | 2047 | 1566.79 | 48.67 | 0.031 |
| S4 random 4096, 4 symbols | 4096 | 4 | 11.82 | 31.24 | 2.64 |

P2 held (rings within 3x), P3 held (Moore needs 2,047 rounds on the chain and Hopcroft is 32x faster), P4 held (2.64, inside 0.2-5).

## What this changes
X02-opt's persistent minimal machine used Moore refinement; the audit's concern was fair, but the effect is confined to setup cost on inputs where Moore needs many rounds. On the redundant ring that X02 and X02-opt used, Moore converges in one round and Hopcroft is not faster (and is 1.7-2.6x slower on machines where almost nothing merges). So the X02 and X02-opt conclusions about query-time behaviour and break-even are unchanged; the worst-case setup cost of the quotient is, however, not a fundamental problem, since an O(k n log n) algorithm exists and works here (32x on the chain).

## Limits
Python timing on a shared machine, a single local run; the Moore timing includes table construction while Hopcroft timing is the partition only, which favours Hopcroft slightly; a hand-written Hopcroft that is not optimised; Paige-Tarjan not implemented (relevant for nondeterministic or labelled transition systems, not for these deterministic machines). No novelty claim: both algorithms are textbook. Single author, no replication.
