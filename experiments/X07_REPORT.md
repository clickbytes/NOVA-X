# X07 — RESOLVE: catalog selection with held-out evaluation

Protocol: [X07_PROTOCOL.md](X07_PROTOCOL.md) (committed before implementation; literature screening in [X07_LITERATURE.md](X07_LITERATURE.md)). Executed commit a14658603a9a2675dc8bfe1c6976900a0220ed54; [CI run 47702334916](https://github.com/clickbytes/NOVA-X/actions/runs/47702334916), job 146248967012 (ubuntu-26.04, CPython 3.14.7). Raw output: [results/X07.json](results/X07.json), sha256 `ab2b2100e8c5a6110df0e46f8012d67e3e8747675965f13a7f124f2a66621307`. The accepted X05 and X06 modules are reused unchanged.

Acceptance: **pass** (correctness and procedure; no regret threshold is an acceptance condition).

## Results

| Check | Result |
|---|---|
| Instances | Heat: 64 training, 128 held-out (different n, H, window size and position, eps, Q, events). Graph: 6 training, 8 held-out |
| Contract violations / unqualified selections | 0 / 0 on all 128 + 8 held-out instances (eps respected, REFINE error <= bound <= eps, all graph closures equal full recomputation) |
| Train/held-out separation | Instance ids and input hashes disjoint; fitting refuses non-training instances (negative control) |
| Fallback | eps = 0 (no float candidate can honour it): exact B1 chosen and equal to the oracle |
| Invalidation | 32-query stream whose medium turns heterogeneous at query 17: guard detected it, one re-selection, every answer within eps |
| Negative controls | 7 rejected (held-out fit, non-finite eps, Q = 0, Q non-integer, unknown candidate, empty catalog, invalid heat request) |

### Held-out regret (total time including selection cost, divided by the per-instance oracle)

| Policy | Heat geomean | Heat worst | Graph geomean | Graph worst |
|---|---:|---:|---:|---:|
| RESOLVE | 1.048 | 1.362 | 2.016 | 5.81 |
| always exact (B1 / full) | 2.151 | 15.20 | 5.006 | 24.26 |
| best fixed on training (REFINE / affected) | 2.040 | 16.23 | **1.004** | 1.034 |

Heat: RESOLVE chose B2 in 64 and REFINE in 64 instances, matched the measured best in 101 of 128, and its geometric-mean regret was 1.008 without events and 1.089 with the adversarial event (whose replay the model does not predict); all five worst cases are that event type, where it chose REFINE while B1 was faster. The calibrated linear model (fitted on training only) had a median relative error of 0.141 without events and 0.174 with them. Selection itself cost 0.2 ms per decision in the stream scenario.

Graph: the probe selector picked the measured-best candidate in 6 of 8 held-out cases (both misses, cycle n = 128 at U = 32 and random n = 128, had candidates within 0.3% of the best), but building and probing all three candidates is itself the dominant cost for short streams (regret 3.1-5.8 at U = 32), and the training-time best fixed choice (affected) was within 3.4% of the oracle everywhere. **For this graph catalog RESOLVE is not supported**: a fixed choice is better.

Invalidation scenario (CI): RESOLVE 51.4 ms, static B2 with fallback 74.0 ms, static REFINE 85.2 ms, static B1 131.0 ms, switch-aware schedule 51.7 ms; RESOLVE / schedule = 0.994.

## Predictions against results

| # | Prediction | Result |
|---|---|---|
| 1 | No violations, no unqualified selection | **Correct** |
| 2 | Heat regret geomean <= 1.25, worst <= 2.0, below both references | **Correct in the recorded run** (1.048, 1.362). A local Windows run of the same code had worst 2.28, so the worst-case bound is not stable under timing noise |
| 3 | Model median relative error <= 0.5 | **Correct** (0.14 / 0.17) |
| 4 | Graph probe geomean regret <= 1.5 | **Wrong** (2.016) |
| 5 | Invalidation <= 1.5x switch-aware schedule | **Correct** (0.994) |
| 6 | Model error larger with events | **Correct** (0.174 vs 0.141) |

## What works / what does not

- Works: a three-parameter linear cost model over logical counts, fitted on 64 training instances, generalises to larger held-out sizes, other windows, tolerances and amortisation counts, and cuts heat total time by about 2x against any fixed policy. Guards (homogeneity for B2, feasibility for REFINE) and the exact fallback behave correctly, and invalidation recovers at negligible selection cost.
- Does not: empirical probing is too expensive for short update streams; the model cannot see replays; one catalog family where a fixed candidate suffices gains nothing from selection.
- B2 has no rigorous float error bound (its eps compliance is checked empirically on every held-out instance, 0 violations); REFINE and B0/B1 use the X06 certificates.

## Limits

Python wall-clock on a shared CI runner; two families and a hand-built catalog of four (heat) and three (graph) candidates; linear model; totals for amortised queries are derived from measured setup and per-query medians except in the invalidation scenario; no novelty claim (this is Rice's algorithm selection problem with a calibrated cost model, see the literature note); no hardware or energy claim.

## Decision and next

X07 accepted. Implementation 8/12, validation 8/12. Decision point D2 outcome: RESOLVE beats the best fixed policy on the heat catalog (outcome A for that family) but not on the graph catalog; no candidate has yet been compared against a strong native baseline, so the hardware stage must be justified by traces (D3), not by these results. Next X08: strict six-opcode RTL with differential checks against the C reference, formal assertions and generic synthesis, using the oss-cad-suite 2026-12-06 toolchain installed in WSL.
