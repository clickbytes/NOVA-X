"""X06-RB: X06 REFINE versus a certified spectral reduced-basis comparator. Protocol: X06_RB_PROTOCOL.md."""
import json
from statistics import median

import numpy as np

import x06_refine as X

N, A_, B_, H = 2048, 1020, 1027, 64
EPSS = (1e-3, 1e-6, 1e-9)
QS = (4, 6)
U0K = ("tri", "noise", "step", "edge_spike")
EVK = ("none", "small", "rare_near", "rare_far")
_CACHE = {}


def basis(n, lam):
    key = (n, lam)
    if key not in _CACHE:
        j = np.arange(1, n + 1)[:, None]; k = np.arange(1, n + 1)[None, :]
        phi = np.sqrt(2.0 / (n + 1)) * np.sin(j * k * np.pi / (n + 1))
        mu = 1 - 2 * lam + 2 * lam * np.cos(np.arange(1, n + 1) * np.pi / (n + 1))
        _CACHE[key] = (phi, mu)
    return _CACHE[key]


def rb_analyze(n, lam, u0, events, a, b, H, eps, ref):
    phi, mu = basis(n, lam)
    w = np.zeros(n); w[a:b + 1] = 1.0 / (b - a + 1)
    c = phi.T @ u0; wk = phi.T @ w
    terms = mu ** H * wk * c
    tails_e = []
    for t, j, A in events:
        terms = terms + (A / 64.0) * mu ** (H - t) * wk * phi[j, :]
        tails_e.append(np.cumsum((phi[j, :] ** 2)[::-1])[::-1])
    tail_u = np.cumsum((c ** 2)[::-1])[::-1]
    wn = np.sqrt((w ** 2).sum())
    bnd = mu ** H * wn * np.sqrt(tail_u)
    for (t, j, A), te in zip(events, tails_e):
        bnd = bnd + abs(A / 64.0) * mu ** (H - t) * wn * np.sqrt(te)
    allow = 1e-12 * (np.abs(terms).sum() + 1e-300)
    bnd = bnd + allow
    cs = np.concatenate([[0.0], np.cumsum(terms)])
    err = np.abs(cs - ref)                        # err[K] = error with K kept modes
    bnd = np.concatenate([bnd, [allow]])          # K = n: nothing dropped
    Kc = int(np.argmax(bnd <= eps)) if (bnd <= eps).any() else n
    ok = np.nonzero(err <= eps)[0]; Ko = int(ok[0]) if len(ok) else n
    violated = bool((err > bnd * (1 + 1e-9) + 1e-15).any())
    full_err = float(abs(cs[n] - ref))
    cost = lambda K: n * K + (b - a + 1) * K + len(events) * K + K
    return dict(Kc=Kc, Ko=Ko, cost_cert=cost(Kc), cost_oracle=cost(Ko), setup_cert=n * Kc, bound_violated=violated, full_err=full_err, err_at_Kc=float(err[Kc]))


def hand_check():
    """n = 1, lambda = 1/4: mu = 1/2, phi = 1, so H = 2 and u0 = [1], w = [1] give mu^2 = 1/4."""
    phi, mu = basis(1, 0.25)
    return abs(float(mu[0] ** 2 * phi[0, 0] * phi[0, 0] * phi[0, 0] * phi[0, 0]) - 0.25) < 1e-15


def run():
    rows = []; idx = 0
    for q in QS:
        lam = 1.0 / q
        for ku in U0K:
            for ke in EVK:
                for eps in EPSS:
                    idx += 1; rng = X.Rng(X.SEED ^ idx)
                    v = X.gen_u0(ku, N, A_, B_, H, rng); ev = X.gen_events(ke, N, A_, B_, H, rng)
                    r = X.request(N, ("H", q), v, A_, B_, H, eps, ev)
                    c1 = X.new_ctr(); ref = X.run_b1(r, "float", c1)
                    cf = X.new_ctr()
                    try:
                        rf = X.run_refine(r, "float", cf); refine_ma = 3 * cf["cell_updates"] + cf["setup_reads"] + cf["guard_evals"] + cf["tail_terms"]
                        refine_B = rf["B"]; refine_err = abs(rf["q"] - ref); infeasible = False
                    except X.Infeasible:
                        refine_ma = refine_B = refine_err = None; infeasible = True
                    rb = rb_analyze(N, lam, np.array(v, dtype=float) / 64.0, ev, A_, B_, H, eps, ref)
                    rows.append(dict(q=q, u0=ku, events=ke, eps=eps, refine_infeasible=infeasible, refine_madds=refine_ma, refine_bound=refine_B, refine_err=refine_err,
                                     b1_madds=3 * c1["cell_updates"] + c1["setup_reads"], **rb))
    return rows


def main():
    rows = run()
    feas = [r for r in rows if not r["refine_infeasible"]]
    ratios = [r["cost_cert"] / r["refine_madds"] for r in feas if r["cost_cert"] > 0]
    kr = [r["Kc"] / r["Ko"] for r in rows if r["Ko"] > 0]
    preds = dict(P1_refine_ge_10x_cheaper_than_rb_cert=all(r["refine_madds"] * 10 <= r["cost_cert"] for r in feas),
                 P2_rb_bound_never_violated=not any(r["bound_violated"] for r in rows),
                 P3_refine_bound_never_violated=all(r["refine_err"] <= r["refine_bound"] * (1 + 1e-9) + 1e-15 for r in feas),
                 P4_median_Kc_over_Ko_ge_1_2=bool(kr) and median(kr) >= 1.2,
                 P5_full_basis_matches_b1=all(r["full_err"] <= 1e-10 * max(1.0, abs(r["full_err"])) + 1e-10 for r in rows),
                 hand_check=hand_check())
    summary = dict(cases=len(rows), refine_infeasible=len(rows) - len(feas), min_ratio_rb_over_refine=round(min(ratios), 2) if ratios else None,
                   median_ratio_rb_over_refine=round(median(ratios), 2) if ratios else None, max_ratio=round(max(ratios), 2) if ratios else None,
                   median_Kc_over_Ko=round(median(kr), 3) if kr else None, median_K_cert=median(r["Kc"] for r in rows))
    print(json.dumps(dict(protocol="X06-RB", summary=summary, predictions=preds, rows=rows,
                          limits="homogeneous family, lambda <= 1/4, arithmetic counts not time, analytic spectral basis only, no POD/greedy or DWR mesh refinement."), indent=1))


if __name__ == "__main__": main()
