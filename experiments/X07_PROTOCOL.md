# X07 — RESOLVE protocol, before implementation

Date: 2026-12-06. Gate X07. Frozen by the commit adding it; later changes only as dated Amendments. Literature screening: [X07_LITERATURE.md](X07_LITERATURE.md) (abstract level; RESOLVE is an instance of Rice's algorithm selection problem, so standard selector baselines apply and no novelty is claimed).

## Question

Given a bounded catalog of verified candidates, does a cost-aware selector choose, from cheap features and with its own cost charged, candidates whose end-to-end time is close to the best candidate on **held-out** instances, never selects a candidate whose qualification guard fails, and falls back or re-selects correctly when an assumption is invalidated?

## Catalog and families

- **F3 heat query** (X06 model, float64): candidates B0 (full), B1 (exact cone), B2 (cached Green kernel, qualified only if all coefficients are equal), REFINE (qualified if the contract is feasible). Instance = (n, H, window, eps, family H|V, data, events, Q) where Q queries share medium, horizon and window and differ only in u_0. Totals: setup once + Q x per-query time (derived from measured medians of one setup and one query, as in X06).
- **F2 reachability update stream** (X05 `Graph`, modes full, affected, delta): instance = (topology, n, update edge, U toggles). Total = construction + U updates.
- Fallback: if no catalog candidate qualifies or the contract is infeasible, run B1 (heat) or full (graph) and record the fallback.

## Selection mechanisms

- **F3 analytic model.** time(c) = theta_s x U_c + theta_v x n x Q (+ for B2 theta_b2s x S + theta_b2q x Q x R). U_c are logical cell updates predicted before running: B0 n x H per query, B1 the exact cone sum, REFINE the cone-and-region sum for rho_0 from the certificate (events unknown, so replays are a model error). S and R are B2 setup and query operation counts. Thetas are fitted by least squares (normal equations, clamped at 0) on **training instances only**, from measured per-candidate times.
- **F2 probe.** Build each candidate, run the first 4 updates on each, extrapolate setup + U x mean update time; continue with the already-built winner (no rebuild). All probe time is charged.
- Selection cost (feature extraction, model evaluation or probing) is measured and added to RESOLVE's total.

## Instances (frozen; seeds 7007 via the X06 splitmix64 stream)

**F3 training (64):** n in {256,512}, H in {32,96}, |W| in {1,8} centred, eps in {1e-6,1e-3}, family in {H lambda 1/4, V seed 3}, Q in {1,16}, data tri+noise, no events.
**F3 held-out (128):** n in {1024,2048}, H in {64,128}, |W| in {4,32} (window at 40% of the domain, so not centred), eps in {1e-5,1e-2}, family in {H, V}, Q in {4,64}, events in {none, rare_adv-style (amp 1e6, t = H//4, distance H//5+8)}. Different n, H, |W|, eps, Q, window position and event content from training; held-out data is measured once and never used for fitting.
**F2 training (6):** n = 64: eight chains of 16, one chain of 64, cycle of 64, each with U in {16,64} toggles of fixed edge (7,8), starting with delete. **F2 held-out (8):** n = 128: eight chains of 16, chain of 128, cycle of 128, random sparse digraph (2n edges, splitmix seed) with toggles of an edge chosen from the stream, U in {32,128}.
**Invalidation scenario (1):** heat stream of 32 queries (n = 1024, H = 128, |W| = 8, eps = 1e-3). Medium is homogeneous for queries 1-16 and heterogeneous (V seed 3) from query 17. Policies: RESOLVE with per-query guard and re-selection, static B2 (falls back to B1 when unsupported), static REFINE, static B1. Report totals including wasted B2 setup.

## Reference policies (held-out)

always-exact (B1 / full), best-fixed-on-training (the single qualified-everywhere candidate with least training total), RESOLVE, per-instance oracle (best measured candidate, selection free). Regret = policy total / oracle total per instance; report geometric mean, median, worst.

## Predictions (before results)

1. Zero contract violations and zero selections of an unqualified candidate on held-out; eps respected (observed error <= certified bound <= eps for REFINE; exact reference from integer B1).
2. F3 RESOLVE regret including selection cost: geometric mean <= 1.25, worst <= 2.0, and geometric mean below both always-exact and best-fixed-on-training.
3. Median relative error of predicted vs measured candidate time on held-out F3 <= 0.5.
4. F2 probe RESOLVE geometric-mean regret <= 1.5; probe overhead dominates for U = 32.
5. Invalidation: RESOLVE total <= 1.5 x the best switch-aware schedule (B2 for queries 1-16 then REFINE, setup counted).
6. Model error is largest on held-out instances with events (replay not modelled).

## Acceptance

Pass if: (i) prediction 1 holds; (ii) held-out instance ids and their data hashes are disjoint from training and fitting reads only training; (iii) selection cost is included in every RESOLVE total; (iv) fallback and invalidation are each exercised and correct; (v) invalid requests (unknown candidate, empty catalog, non-finite eps, negative Q, held-out id used for fitting) are rejected; (vi) all regrets reported including unfavourable ones. No regret threshold is an acceptance condition. A selector that does not beat the best fixed candidate in geometric mean is reported as "RESOLVE not supported for this catalog".

## Limits

Python wall-clock on a shared CI runner (noisy, descriptive; decisions may differ between runs); two families only; the catalog is small and hand-built; the analytic model is linear in logical counts; no novelty claim; no hardware claim; Q-amortised totals are derived, not streamed, except the invalidation scenario which is executed.

Command: `python3 experiments/x07_resolve.py > x07-result.json`.
