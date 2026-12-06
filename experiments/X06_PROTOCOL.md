# X06 — REL-REFINE protocol, before implementation

Date: 2026-12-06. Gate X06 of the fixed 12-gate roadmap. This file is frozen by the commit that adds it; any later change is an appended, dated **Amendment** section, never a silent edit. Keep X00–X05 and upstream intact.

## Question and scope

Can an error-controlled, observable-directed reduction of a linear stencil problem (a) keep a certified full-horizon error bound that is never violated, (b) do less logical work than the exact dependence-cone method, and (c) recover, with all costs charged, when an online rare event invalidates its assumption?

Scope limit, stated up front: the adaptive representation in X06 is **adaptive support** (how far from the observation window state is kept), not adaptive grid spacing. Spatial coarsening was analysed during design; for explicit FTCS the one-step defect of a linear-interpolation reconstruction is of the same order as the true update, so a coarsening guard would be vacuous. Coarsening is deferred to a separate preregistered follow-up and is **not** claimed here.

## Model

Cells 0..n-1, zero Dirichlet values outside. Per-cell coefficient lambda_i = p_i/q with integers 1 <= p_i <= q/2 (so 0 < lambda_i <= 1/2). One step: u'_i = lambda_i u_{i-1} + (1 - 2 lambda_i) u_i + lambda_i u_{i+1}. Family H: lambda_i constant. Family V: lambda_i varies per cell (q = 8, p_i in {1,2,3,4}, drawn by splitmix64). Initial state u_0 = v/64 with integer v. Online events (t, j, amp): before step t+1 add amp to cell j, t in [0, H-1]. Observable q = (1/|W|) sum_{i in W} u_H(i), W = [a,b] contiguous. Contract: absolute error budget eps >= 0. Output is either a value with a certified bound B <= eps, or an explicit rejection.

Facts used (analytical, tested below, not assumed): T is row-stochastic with row i = step distribution of a symmetric chain (-1, 0, +1 w.p. lambda_i, 1-2lambda_i, lambda_i), so u_H(i) = E_i[u_0(X_H)] + sum_e amp_e P_i(X_{H-t_e} = j_e), killed at the zero boundary. X is a martingale with increments in [-1,1]; Azuma–Hoeffding with Doob's maximal inequality gives P(max_{s<=m} S_s >= x) <= exp(-x^2/(2m)), and the walk cannot move more than m cells in m steps (exact zero beyond).

## Certificate

Region R(rho) = {i : a-rho <= i <= b+rho} ∩ [0,n-1]; state outside R is dropped and treated as zero (killing). Margin x = rho+1 is the distance from W to the nearest excluded cell; a side is *open* if that excluded cell exists inside the domain. With s open sides and horizon m:
exit(rho,m) = 0 if x > m or s = 0, else s * exp(-x^2/(2m)).
hit(d,m) = 0 if d > m else exp(-d^2/(2m)), d = distance from W to the cell.
B(rho) = M0*exit(rho,H) + sum_e |amp_e| * term_e + B_round, where M0 = max |u_0| over cone cells (distance <= H from W), term_e = hit(d_e,m_e) if j_e is outside R(rho), min(exit(rho,m_e), hit(d_e,m_e)) if inside, m_e = H - t_e. B_round = 0 for exact arithmetic; for float64 B_round = 5u*M_max*H + (|W|+1)*u*M_max with u = 2^-53, M_max = 2*(M0 + sum|amp_e|). A float bound is multiplied by (1 + 2^-40) before use. B is nonincreasing in rho; rho = H gives B = B_round (exact cone).

## Candidates and baselines

- **B0** full-state evolution of all n cells for H steps.
- **B1** exact dependence cone: at step t only cells within H-t of W.
- **B2** exact cached Green's function by method of images (family H only; explicit "unsupported" for family V). Setup = kernel tables, counted; per-query = dot product plus event terms.
- **REFINE** online: choose smallest rho_0 with M0*exit(rho_0,H) + B_round <= eps/2 (events unknown at start; the candidate must not look ahead). Evolve on R(rho) intersected with the cone. At each event batch recompute B(rho) with the events seen so far; if B > eps choose the smallest rho' > rho with B(rho') <= eps, discard the pass and **replay from t=0** with the retained u_0 and event log (replay cost counted). If no rho <= H satisfies B <= eps (float with eps < B_round) report infeasible. Accept only B_final <= eps.
- **Oracle** (separate file, imports no candidate code): Python Fractions with an explicit triple-list matrix; plus brute-force enumeration of all 3^H killed paths for tiny cases to validate the oracle itself.

Exact mode uses integers with scale q^t (candidate, B0, B1, B2); float mode uses float64 coefficients p/q.

## Cases (frozen)

Seed base 6006; splitmix64 streams keyed by (6006, case index). Data types: tri (v_j = |3j mod 128 - 64| - 32), noise (v in [-64,64]), step (v = 64 for j < n/2), edge_spike (single v = 64 at distance ceil(H/2) from the nearer window edge, right side if tied). Events: none; small (3 events, t = (k+1)H//4, random cell, v in [-8,8]); rare_near (one event amp 1000 at t = H//4, distance ceil(0.4H) from W on an open side); rare_far (amp 1000 at t = 0 on the farthest cell).

- **Tier A** (exhaustive small): n in {9,12}, all windows (45 + 78 = 123), H = 1..6, four configurations (H: lambda 1/4, 1/3, 1/2; V seed 1), eps in {0, 1/10, 1}, events in {none, small}, data noise: 17,712 cases. Oracle cross-check by path enumeration on the H <= 4, events-none subset: 123 x 4 x 4 = 1,968 cases.
- **Tier B**: (n,H) in {(64,40),(160,100)}, windows {[0,0], [n/2-1, n/2+2], [n-16, n-1]}, families {H: lambda 1/4; V seed 2}, eps in {0, 1e-6, 1e-3, 1e-1}, data (4), events (4): 768 cases. Each also run in float64.
- **Negative controls**: lambda <= 0 or > 1/2; asymmetric coefficients; empty, reversed or out-of-range window; H < 1 or non-integer; eps < 0 or non-finite; event with bad t, j or non-finite amp; observable other than window mean (gradient, max); n*H over the cap 5,000,000; bool as int; float eps = 0 (infeasible, must be reported, not hidden). Rejections must not modify inputs.

## Predictions (written before any result)

1. Zero violations of the certified bound by REFINE (exact and float) in all tiers; B0, B1, B2 equal the oracle exactly in exact mode.
2. The certificate is conservative: median B/observed error >= 10 over cases with nonzero observed error.
3. Timing scenarios (n = 4096, float64): at H = 512, eps = 1e-3, REFINE uses <= 0.5x the cell updates of B1 and >= 5x fewer than B0.
4. REFINE is >= 2x faster than B1 in wall time in that scenario (descriptive).
5. B2 beats REFINE per query after setup; for one query REFINE beats B2; break-even <= 40 queries at H = 512.
6. rare_near with eps <= 1e-3 triggers >= 1 replay in >= 90% of cases; REFINE including replay stays cheaper than B1 in >= 50% of the rare_near timing cases.
7. eps = 0 (exact) gives REFINE cell updates equal to B1; a whole-domain window makes all methods equal cost (dense control, no savings).

## Timing (descriptive only)

n = 4096, |W| = 8 centred, data tri + noise, family V seed 3 unless noted; five repetitions, rotated method order, median of perf_counter_ns, setup and query reported separately, verification outside the timed region against exact B1. Scenarios: S1 H=128 V; S2 H=512 V; S3 H=512 H-family lambda 1/4 (B2 applicable); S4 H=512 V with rare_near; S5 dense control, W = [0, n-1], H = 128. Report logical counts (cell updates, guard evaluations, replays, rho_0, rho_final, region size, stored cells, retained input cells), B, observed error. Break-even queries are derived from medians.

## Acceptance

Pass if: (i) every tier-A and tier-B case satisfies observed error <= B <= eps for every accepted REFINE result, exact and float; (ii) B0/B1/B2 equal the oracle exactly in exact mode; (iii) the oracle agrees with path enumeration on all 1,968 cases; (iv) all negative controls are rejected or reported infeasible as specified without mutating inputs; (v) all counts, including unfavourable cases and replays, are reported. No speedup threshold. Falsifier: any accepted result with error above its bound or above eps, or a baseline differing from the oracle. A failed prediction is reported, not repaired.

## Limits

Linear symmetric nearest-neighbour model only; no nonlinear, drift or spatial-coarsening claims; Python timing on a CI runner is descriptive; B2 is a stronger specialised baseline and is expected to dominate on repeated homogeneous queries; the certificate uses Azuma–Hoeffding and is conservative by design; no novelty claim (finite-state-projection truncation, goal-oriented adaptivity and Green's-function methods are established prior art, see X06 literature note when added); no hardware, energy or URF-integration claim (URF0 expression of the step is noted as future work, not tested here).

Commands: `python3 experiments/x06_refine.py > x06-result.json` (also in CI). Environment recorded in the result.

## Amendment 1 — 2026-12-06, before any recorded run

Why. A local development run (not recorded; Windows, CPython 3.14.7) passed the frozen tiers A and B on the first attempt. A mutation test with deliberately weakened certificates showed the grid has no power over the event terms: scaling the data term by 1e-3 produced 20,332 + 376 failures, but scaling the event hit term by 1e-3, or ignoring events in the bound altogether, produced **0** failures. The reason is that events in tiers A and B are either small against the data term or far inside the Hoeffding slack, so the event term is never tight. A pass on that grid alone would not support the event claim. Nothing frozen above is changed; the following is added.

1. **Tier C (events only, exhaustive small).** n = 9; windows with width <= 3 (24); H in {2,4,6}; four configurations as in tier A; u_0 = 0; a single event (t, j, amp = 1) for every cell j and t in {0, H//2, H-1} (deduplicated: 8 (H,t) pairs x 9 cells = 72); eps in {0, 1/10, 1}. 24 x 4 x 72 = 6,912 bases, **20,736 cases**. Oracle and baseline checks as in tier A, exact and float.
2. **Mutation-power check (part of acceptance).** Each of five mutants must be detected (at least one failed check) on tier A or tier C: M1 exit term x 1e-3 (tier A); M2 hit term x 1e-3 (tier C); M3 events ignored in the bound (tier C); M4 events dropped from the baselines' evolution (tier C); M5 exit term without the two-sided union (tier A). An undetected mutant fails acceptance.
3. **Scenario S6 (timing).** As S2 (n = 4096, H = 512, family V seed 3, eps = 1e-3) with one adversarial event: t = H//4, amp = 1e6 (A = 64,000,000), at distance H//5 + 8 = 110 from the window on the side with more room (right if tied). Designed so the guard must refine and replay; reports recovery cost. S4 stays as frozen.
4. **Clarifications.** Side rule for edge_spike, rare_near and S6: the side with more room (right if tied), position clamped to the domain. Prediction 6 is evaluated literally as frozen (all tier-B rare_near cases with eps <= 1e-3, including eps = 0 where a replay is impossible); S6 is reported in addition, not instead. Predictions are evaluated automatically in the result JSON.
5. **Acceptance (vi).** Tier C has zero violations and all five mutants are detected.
