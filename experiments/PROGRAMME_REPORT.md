# NOVA-X programme report after gates X00-X11

Date: 2026-12-07. All twelve core gates were accepted on their documented criteria (see [STATUS](../STATUS.md)). This report states, for each hypothesis, what was shown, at what level of evidence, and what was not.
Evidence levels: A analytical bound, S simulated result, M measured result (wall clock or cycle-accurate simulation), R independent replication (none exists), P proof (only where stated).
An inherited result is not independent replication, and every result below is single-author, single-repository.

## H1-H5 (from [HYPOTHESIS.md](../HYPOTHESIS.md))
| Hypothesis | Status | Evidence | Where |
|---|---|---|---|
| X-H1 soundness | Holds for the finite pilot; not proven in general | S/M: 205 suite cases and about 1.1M trace comparisons (X02-opt), exhaustive small domains in X02-X06, 1.18M RTL steps; independent oracles; mutation tests on every harness | X02-X10 reports |
| X-H2 coverage (>= 20/24 categories) | Not met: 6/24 (25%) by a mechanical rule | M of the rule on the frozen manifest; lower bound for the current interpreter only | [X10](X10_REPORT.md) |
| X-H3 parity (>= 20/24 within 1.25x of strong baseline) | Not met for the Python reference interpreter (0/24; 1,705x to 27,995x slower than native C); not tested for any native or hardware URF executor | M | X10 |
| X-H4 specialisation (>= 3 categories at >= 2x time or <= 0.5x energy) | Not met in the suite (0 categories); energy untested. Algorithmic wins exist elsewhere but are labelled separately: X06 certified truncation 2.85x faster than the exact cone at H=512; REL-DELTA 9.6x over full recompute on a local graph workload, then dominated 3.7x-270x by a plain bitset baseline (X05b) | M | X05, X05b, X06, X10 |
| X-H5 architecture (common mechanism beats conventional hardware on the same reductions) | Supported only narrowly: a fixed gather-reduce engine uses 6.76x (zero-wait instruction port) to 8.35x (shared bus) fewer cycles than PicoRV32 on one sparse multiply-accumulate loop and about a quarter of its generic area; analytic bound against a 1-IPC core is about 1.7x; not tested against pipelined, SIMD or GPU hardware | S (cycle-accurate RTL simulation) and A; synthesis-level area, no layout | X09, X11 |

## Mechanism summary
- REL-QUOTIENT (X02, X02-opt): exact and cheap in state (4096 states to 2 classes), but no speed advantage once the baseline validates inputs equally; amortisation break-even needs 84k-224k queries.
- Exact reductions (X03, X04): correct and bounded; URF0 expresses four kernel families in a small descriptor language.
- REL-DELTA (X05, X05b): correct; useful against full recompute; dominated by a bit-parallel closure on every tested graph workload.
- REL-REFINE (X06): certified online support truncation never violated its bound and used 0.33x the exact-cone updates; a cached Green kernel wins on repeated queries; recovery can cost more than the exact cone.
- RESOLVE (X07): calibrated selector beat fixed policies on the heat catalog (held-out geometric regret 1.05) but not on the graph catalog; wall-clock selection is noisy across machines.
- REL-RTL (X08, X09, X11): strict RTL matches the C reference with an inductive proof of listed properties; the hybrid engine is bit-exact and bus-bound; sky130hd mapping is pre-layout only.

## Negative and failed results (all reported in the gate reports)
X02 performance hypothesis; X05 timing on cyclic and event-star workloads and the X05b dominance; X06 predictions 6 and 7 (replay share, tier C cost); X07 graph catalog and prediction 4; X09 analysis claim about instruction fetch (corrected in X10); X10 H2-H4; X11 P2 (core delay vs engine); X02-opt P2 and P1 amortisation clause; PCA P01 selection regret up to 1.70x.

## What was not done
No independent replication; no external request was sent (it needs the author). No full-text novelty audit beyond the X07 literature note: no novelty or priority claim is made anywhere. No native URF executor, no GPU, SIMD or GraphBLAS baselines, no measured energy, no place-and-route or signoff timing, no fabrication, no operating-system or full-computer claim.
Gates were counted on their own acceptance criteria; several protocols were written after code (X08, X09), disclosed in the reports.

## Open questions
1. Does a native URF executor (C or hardware) get within 1.25x of strong baselines on the six expressible categories? 2. Does the X09 engine keep a gap against a pipelined 1-IPC or SIMD core with a Harvard memory system? 3. Can any category outside the 6 be encoded with the existing operations without hidden host work? 4. Does REL-DELTA beat bitset-reuse on any dynamic workload? 5. Switching-activity and place-and-route numbers for the engine and the strict core. 6. PCA: charged-cost selection regret (PCA:Q-0006), WAIT/WAKE semantics, bank-level RTL.

## Next-programme proposal (needs an author decision)
(a) Native C URF executor with the six-category baselines and a bitset/GraphBLAS comparison; (b) OpenROAD flow for the engine with a declared clock and simulated switching activity; (c) external replication request using [REPRODUCE.md](../REPRODUCE.md); (d) PCA P03-P07 or closing the PCA track (author choice).
