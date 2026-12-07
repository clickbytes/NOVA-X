# X06-RB protocol: X06 REFINE versus a certified spectral reduced-basis comparator (literature gap from the 2026-12-07 audit)

Frozen before any X06-RB code or run. Side path; no core gate or denominator change. X06 is not edited and its `x06_refine.py` is imported unchanged. The audit (excerpt level only: reduced-basis and dual-weighted-residual papers) noted that X06's certified truncation was not compared with a reduced-basis method.

## Question
For the X06 problem (1D FTCS heat stencil, zero Dirichlet, observable = window mean after H steps, homogeneous family H with lambda = 1/q), how much arithmetic does a certified reduced-basis (RB) method need to reach the same tolerance, compared with X06 REFINE and with the exact dependence cone (B1)?

## Comparator
Exact eigenbasis of the symmetric tridiagonal Toeplitz operator, sine modes phi_k, eigenvalues mu_k = 1 - 2 lambda + 2 lambda cos(k pi / (n+1)), non-increasing in k and >= 0 for lambda <= 1/4. RB(K) keeps the K largest modes. Value = sum over kept k of mu_k^H w_k c_k plus, for each event (t, j, A): A * mu_k^(H-t) w_k phi_k(j), with c_k = phi_k . u0 and w_k = phi_k . w (w = window-mean weights). Certified bound (symmetric operator, Cauchy-Schwarz): Bnd(K) = mu_{K+1}^(H) ||w||2 ||(I-P)u0||2 + sum_events |A| mu_{K+1}^(H-t) ||w||2 ||(I-P)delta_j||2, plus float rounding allowance 1e-12 * (sum of |terms|). Minimal K with Bnd(K) <= eps ("RB-cert"); minimal K whose true error against the float B1 value is <= eps ("RB-oracle", favourable, uses the true error, not certified). Arithmetic charged as multiply-adds: projection n*K for u0, (b-a+1)*K for w_k, K per event, K for the value sum; setup (basis tabulation) n*K counted separately and also reported. Matching X06 charge: 3 multiply-adds per cell update plus 1 per setup read.

## Cases
n = 2048, window [1020, 1027], H = 64, lambda = 1/4 and 1/6 (q = 4, 6), eps in {1e-3, 1e-6, 1e-9}, u0 kinds tri, noise, step, edge_spike (X06 generators, seed 20261206), event kinds none, small, rare_near, rare_far (X06 generators). 96 cases. Both X06 REFINE (float mode) and the comparators are compared with an exact reference value (X06 B1, float).

## Predictions
P1 X06 REFINE needs at least 10x fewer multiply-adds than RB-cert in every case where it does not raise Infeasible (localized observable, global modes). P2 RB-cert's bound is never violated by the true error. P3 REFINE's certified bound is never violated by the true error (inherited X06 claim, rechecked here). P4 RB-cert K is at least 1.2x RB-oracle K in the median case. P5 RB error with K = n equals the B1 value within 1e-10 relative (check of the comparator).
Hand check: lambda = 1/4 gives mu_k = cos^2(k pi / (2(n+1))); for n = 1 the single mode is sin(pi/2) = 1 with mu = 1/2 and for n = 1, H = 2, u0 = [1], w = [1] the value is 1/4.

## Acceptance
Comparator checks pass (P5, hand check), predictions reported with failures stated, conclusions limited to this problem and these parameters. Limits: only the homogeneous family (spectral basis exists only there; family V is left unsupported); only lambda <= 1/4; arithmetic counts, not time; spectral RB is the strongest simple RB variant because the basis is analytic, a POD or greedy basis is not tested; no DWR adaptive mesh refinement implemented; single author, no replication.
