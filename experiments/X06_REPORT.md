# X06 — REL-REFINE: certified support truncation

Protocol: [X06_PROTOCOL.md](X06_PROTOCOL.md), committed before implementation as d416c68 and amended once (Amendment 1, a993e24) before any recorded run. Executed commit 306be230fc025c02fc7030b6cffe3d83a004dcd3; [CI run 47701348748](https://github.com/clickbytes/NOVA-X/actions/runs/47701348748), job 146245890953 (ubuntu-26.04, CPython 3.14.7). Raw output: [results/X06.json](results/X06.json), sha256 `29331da0f1c028102248974c53cb14ccb4418d1e962765855018499293183fc`. A local Windows run (CPython 3.14.7) reproduced every count, the three tier input hashes and the six timing-request hashes exactly; only timings differ.

Acceptance: **pass** for the declared linear symmetric nearest-neighbour model; scope is *adaptive support* only (no grid coarsening, no nonlinear or drift terms).

## What was run

| Check | Result |
|---|---|
| Tier A (exhaustive small, exact + float) | 17,712 cases, 0 failures |
| Tier B (n,H up to 160,100; four data types, four event types) | 768 cases, 0 failures |
| Tier C (events only, added by Amendment 1) | 20,736 cases, 0 failures |
| Baselines B0/B1/B2 against the Fraction oracle (exact mode) | 35,724 comparisons, all identical; 0 accounting-identity mismatches (B0 = n·H, B1 = cone sum) |
| Oracle against brute-force path enumeration | 1,968 cases identical; 8 hand-computed values |
| Tail lemma against exact DP (two-sided, one-sided, endpoint) | 2,130 checks, 0 violations; exactly zero beyond reach |
| Negative controls | 19: 17 invalid requests rejected without mutating input, float eps = 0 reported infeasible, B2 refuses heterogeneous coefficients |
| Mutation power (Amendment 1) | 5/5 deliberately weakened implementations detected |
| Timing verification | every method within its declared tolerance of exact B1 in all six scenarios |

Every accepted result satisfied observed error <= certified bound <= eps, exact (Fractions) and float64 (declared rounding term included). Float with eps = 0 is infeasible by construction (the declared rounding bound is positive) and was reported as such in 5,904 + 192 + 6,912 cases rather than hidden.

## Disclosure: the frozen grid was not enough

A development run passed tiers A and B on the first attempt. A mutation test then showed those tiers had **no power over the event terms**: scaling the event bound by 1e-3 or ignoring events in the bound produced 0 failures, while weakening the data term produced 20,708. The event contributions were either small against the data term or buried in the Hoeffding slack. Before any recorded run, Amendment 1 added tier C (zero data, one unit event at every position and three times), the five-mutant detection requirement and scenario S6. Without that amendment the passing tiers A and B would not have supported the event claim.

## Predictions against results

| # | Prediction (frozen) | Result |
|---|---|---|
| 1 | Zero violations; baselines equal the oracle | **Correct** |
| 2 | Median bound/observed error >= 10 | **Correct**: A 38.7 (86% of samples >= 10), B 6.8e7 (100%), C 7.1 (36% >= 10; the certificate is nearly tight on single-event cases) |
| 3 | At H = 512, eps = 1e-3: REFINE <= 0.5x B1 updates, >= 5x fewer than B0 | **Correct**: 0.328x and 24.0x |
| 4 | REFINE >= 2x faster than B1 (descriptive) | **Correct**: 2.85x (CI, Python) |
| 5 | B2 faster per query; one query REFINE faster than B2 including setup; break-even <= 40 | **Correct**: 0.38 ms vs 9.36 ms per query; single query B2 33.1 ms vs REFINE 9.4 ms; break-even 4 queries |
| 6 | rare_near replays in >= 90% of cases with eps <= 1e-3; REFINE stays cheaper than B1 in >= 50% of rare_near timing cases | **Wrong (first clause)**: 72 of 144 (50%). Half the cases are eps = 0, where the cone is already exact, and at H = 512 the event lies far beyond the Hoeffding reach, so S4 never replays. The second clause held for S4 (the only frozen rare_near timing case) |
| 7 | eps = 0 gives REFINE updates equal to B1; dense control equal cost | **Partly wrong**: equal in 5,904/5,904 (tier A) and 192/192 (tier B) and in the dense control (524,288 updates for all three), but in tier C REFINE equalled B1 in 2,404 of 6,912, was cheaper in 2,956 (events provably unreachable) and **more expensive in 1,552** (see recovery cost below) |

## Timing (CI, Python, descriptive; five repetitions, median)

| Scenario | B0 ms | B1 ms | REFINE ms | Updates B0 / B1 / REFINE | rho0 -> rho | Replays | Bound | Observed error |
|---|---:|---:|---:|---|---|---:|---:|---:|
| S1 V, H=128 | 50.3 | 2.29 | 1.64 | 524,288 / 17,280 / 10,308 | 44 -> 44 | 0 | 4.6e-4 | 8.2e-10 |
| S2 V, H=512 | 196 | 26.0 | 9.12 | 2,097,152 / 265,728 / 87,222 | 89 -> 89 | 0 | 4.6e-4 | 3.0e-10 |
| S3 H-family, H=512 (B2 0.38 ms/query, 32.7 ms setup) | 202 | 26.9 | 9.36 | 2,097,152 / 265,728 / 87,222 | 89 -> 89 | 0 | 4.6e-4 | 1.4e-9 |
| S4 V, H=512, rare_near event | 202 | 26.8 | 9.32 | same as S2 | 89 -> 89 | 0 | 4.6e-4 | 3.0e-10 |
| S5 dense control (whole-domain window) | 50.6 | 50.5 | 51.0 | 524,288 each | 0 -> 0 | 0 | 0 | 6.9e-20 |
| S6 V, H=512, adversarial event (amp 1e6, d=110) | 201 | 26.5 | 14.96 | 2,097,152 / 265,728 / 142,464 | 89 -> 128 | 1 | 7.8e-4 | 2.2e-17 |

Cost of recovery in S6: the aborted first pass spent 23,808 updates before the event arrived and was discarded; REFINE still used 0.536x the updates of B1 and 1.77x less time. The observed errors are 10^5 (S1, S3) to 10^13 (S6) times smaller than the certified bounds, so the certificate is safe but loose; a tighter tail bound (Bernstein, exact binomial) would shrink the region further, which was not evaluated.

## What works

- A closed-form, O(1)-per-evaluation certificate (Azuma–Hoeffding exit probability plus per-event hit probability) that was never violated in 39,216 exact and 26,208 float comparisons, covers the full horizon, online events and rounding, and is tested against exact probabilities and against five deliberately broken variants.
- With a stated error budget REFINE does 3x less logical work than the exact cone and 24x less than full evolution at H = 512, and degenerates exactly to the cone at eps = 0 on data cases and to full cost on the dense control, as designed.
- Online refinement with replay stays correct; infeasible contracts are reported, not hidden.

## What does not

- Recovery is not free: when an online guess is wrong REFINE can cost more than the exact cone (1,552 of 6,912 eps = 0 event-only cases; S6 spent 16.7% of its updates on the discarded pass). The 90% replay prediction was wrong.
- For repeated queries on a homogeneous medium the cached Green's function (B2) dominates (about 24x faster per query once its 32.7 ms setup is paid; break-even after 4 queries). REFINE only wins for one-shot queries or heterogeneous media, where B2 is unsupported.
- The scope is narrow: one linear symmetric model, Python timing on a CI runner, no URF integration, no spatial coarsening, no hardware or energy claim. The step is expressible as a URF0 affine descriptor but that was not executed.
- No novelty claim. State-space truncation with provable error bounds (for example finite state projection), goal-oriented adaptivity and Green's-function methods are established prior art; the literature audit is still open.

## Decision and next

X06 accepted (D1 outcome A: correct, and REFINE saves work over the exact cone in the measured regime; the negative recovery and B2 results go into the X07 catalog). Implementation 7/12, validation 7/12. Next X07 RESOLVE: first a literature note (partition refinement, goal-oriented adaptivity, algorithm selection) as a separate commit, then a common candidate interface so RESOLVE can choose among B0/B1/B2/REFINE and the X02–X05 candidates with held-out inputs and charged selection cost.
