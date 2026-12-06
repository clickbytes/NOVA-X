"""X07 RESOLVE: cost-aware selection over verified candidates (X05 graph, X06 heat).

Implements experiments/X07_PROTOCOL.md. Reuses the accepted X05 and X06 modules unchanged.
Wall-clock decisions are noisy by nature; correctness checks are deterministic.
"""
import hashlib
import json
import math
import platform
import statistics
import sys
import time
from fractions import Fraction as F

import x05_delta as X5
import x06_refine as R

SEED = 7007


def tmed(fn, reps=3):
    ts, out = [], None
    for _ in range(reps):
        t0 = time.perf_counter_ns()
        out = fn()
        ts.append(time.perf_counter_ns() - t0)
    return statistics.median(ts) / 1e6, out


def geomean(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs))


# ------------------------------------------------------------------ least squares

def lstsq(rows, ys):
    """Non-negative relative least squares through the origin (normal equations, active-set drop)."""
    rows = [[x / y for x in r] for r, y in zip(rows, ys)]
    ys = [1.0] * len(ys)
    active = list(range(len(rows[0])))
    while active:
        k = len(active)
        A = [[sum(r[i] * r[j] for r in rows) for j in active] for i in active]
        b = [sum(r[i] * y for r, y in zip(rows, ys)) for i in active]
        for c in range(k):
            p = max(range(c, k), key=lambda i: abs(A[i][c]))
            A[c], A[p], b[c], b[p] = A[p], A[c], b[p], b[c]
            if abs(A[c][c]) < 1e-30:
                A[c][c] = 1e-30
            for i in range(c + 1, k):
                f = A[i][c] / A[c][c]
                for j in range(c, k):
                    A[i][j] -= f * A[c][j]
                b[i] -= f * b[c]
        x = [0.0] * k
        for i in range(k - 1, -1, -1):
            x[i] = (b[i] - sum(A[i][j] * x[j] for j in range(i + 1, k))) / A[i][i]
        neg = [i for i in range(k) if x[i] < 0]
        if not neg:
            out = [0.0] * len(rows[0])
            for i, a in enumerate(active):
                out[a] = x[i]
            return out
        active.pop(neg[0])
    return [0.0] * len(rows[0])


# ------------------------------------------------------------------ F3 heat instances

def heat_instance(split, idx, n, H, wsize, eps, fam, Q, evk, seed):
    centred = split == "train"
    a = n // 2 - wsize // 2 if centred else int(0.4 * n)
    b = a + wsize - 1
    v = R.timing_data(n, seed)
    cfg = ("H", 4) if fam == "H" else ("V", 3)
    ev = R.gen_events(evk, n, a, b, H, R.Rng(SEED * 1_000_003 + seed))
    r = R.request(n, cfg, v, a, b, H, eps, ev)
    return dict(id="%s-%d" % (split, idx), split=split, n=n, H=H, w=wsize, eps=eps, fam=fam, Q=Q,
                ev=evk, req=r, sha=hashlib.sha256(json.dumps(r, sort_keys=True).encode()).hexdigest())


def heat_sets():
    train, held, k = [], [], 0
    for n in (256, 512):
        for H in (32, 96):
            for w in (1, 8):
                for eps in (1e-6, 1e-3):
                    for fam in ("H", "V"):
                        for Q in (1, 16):
                            k += 1
                            train.append(heat_instance("train", k, n, H, w, eps, fam, Q, "none", k))
    for n in (1024, 2048):
        for H in (64, 128):
            for w in (4, 32):
                for eps in (1e-5, 1e-2):
                    for fam in ("H", "V"):
                        for Q in (4, 64):
                            for evk in ("none", "rare_adv"):
                                k += 1
                                held.append(heat_instance("held", k, n, H, w, eps, fam, Q, evk, k))
    return train, held


def qualified(r):
    q = ["B0", "B1"]
    if r["eps"] >= 1e-9:
        q.append("REFINE")
        if R.is_homogeneous(r):
            q.append("B2")
    return q


def measure_heat(inst):
    r = inst["req"]
    cands = qualified(r)
    out = {}
    exact = R.run_b1(r, "exact", R.new_ctr())
    eps = r["eps"]
    for c in cands:
        if c == "B0":
            t, q = tmed(lambda: R.run_b0(r, "float", R.new_ctr()))
            out[c] = dict(setup_ms=0.0, query_ms=t, q=q, ctr=None)
        elif c == "B1":
            t, q = tmed(lambda: R.run_b1(r, "float", R.new_ctr()))
            out[c] = dict(setup_ms=0.0, query_ms=t, q=q)
        elif c == "REFINE":
            ctr = R.new_ctr()
            t, res = tmed(lambda: R.run_refine(r, "float", R.new_ctr()))
            R.run_refine(r, "float", ctr)
            out[c] = dict(setup_ms=0.0, query_ms=t, q=res["q"], B=res["B"], updates=ctr["cell_updates"])
        else:
            sc = R.new_ctr()
            ts, S = tmed(lambda: R.b2_setup(r, "float", R.new_ctr()))
            R.b2_setup(r, "float", sc)
            tq, q = tmed(lambda: R.b2_query(r, S, "float", R.new_ctr()))
            out[c] = dict(setup_ms=ts, query_ms=tq, q=q, setup_ops=sc["setup_ops"])
    for c, d in out.items():
        d["total_ms"] = d["setup_ms"] + inst["Q"] * d["query_ms"]
        d["error"] = float(abs(F(d["q"]) - exact))
        d["contract_ok"] = d["error"] <= eps and (c != "REFINE" or (d["error"] <= d["B"] <= eps))
    return out


# ------------------------------------------------------------------ F3 model

def logical(inst):
    """Predicted logical work from cheap features. Returns (features dict, selection-time ops)."""
    r = inst["req"]
    n, H = r["n"], r["H"]
    a, b = r["window"]
    f = dict(n=n, U_B0=n * H, U_B1=R.b1_updates(n, a, b, H))
    ctr = R.new_ctr()
    lo, hi = max(0, a - H), min(n - 1, b + H)
    M0 = max(abs(x) for x in r["u0"][lo:hi + 1]) / 64.0
    rho = R.smallest_rho(r, M0, [], 0, r["eps"] / 2.0, "float", False, ctr)
    if rho is not None and R.bound(r, M0, [], rho, "float", True, ctr) > r["eps"]:
        rho = R.smallest_rho(r, M0, [], 0, r["eps"], "float", True, ctr)
    if rho is None:
        f["U_REFINE"] = None
    else:
        rl, rh = max(0, a - rho), min(n - 1, b + rho)
        f["U_REFINE"] = sum(min(rh, b + H - t - 1) - max(rl, a - (H - t - 1)) + 1 for t in range(H))
    f["S"] = 3 * H * (H + 1) + 2 * (b - a + 1) * (2 * H + 1)
    f["R"] = (hi - lo + 1) + len(r["events"]) * (b - a + 1) * 2
    return f


class Model:
    def __init__(self):
        self.ts = self.tv = self.qb = self.qv = self.sb = 0.0

    def fit(self, insts, meas):
        rows, ys, brows, bys, srows, sys_ = [], [], [], [], [], []
        for inst in insts:
            if inst["split"] != "train":
                raise ValueError("calibration may read training instances only")
            f = logical(inst)
            for c, d in meas[inst["id"]].items():
                if c == "B2":
                    brows.append([f["R"], f["n"]])
                    bys.append(d["query_ms"])
                    srows.append([f["S"]])
                    sys_.append(d["setup_ms"])
                else:
                    u = {"B0": f["U_B0"], "B1": f["U_B1"], "REFINE": f["U_REFINE"]}[c]
                    rows.append([u, f["n"]])
                    ys.append(d["query_ms"])
        self.ts, self.tv = lstsq(rows, ys)
        self.qb, self.qv = lstsq(brows, bys)
        self.sb = lstsq(srows, sys_)[0]
        return self

    def predict(self, inst, f, c):
        Q = inst["Q"]
        if c == "B2":
            return self.sb * f["S"] + Q * (self.qb * f["R"] + self.qv * f["n"])
        u = {"B0": f["U_B0"], "B1": f["U_B1"], "REFINE": f["U_REFINE"]}[c]
        return Q * (self.ts * u + self.tv * f["n"])


CATALOG = {"B0", "B1", "B2", "REFINE"}


def resolve_select(model, inst, catalog=None):
    """Returns (candidate or 'EXACT_FALLBACK', predicted dict)."""
    r = inst["req"]
    if catalog is not None and (not catalog or not set(catalog) <= CATALOG):
        raise ValueError("catalog must be a non-empty subset of the known candidates")
    if not (type(r["eps"]) in (int, float) and math.isfinite(r["eps"]) and r["eps"] >= 0):
        raise ValueError("eps")
    if type(inst["Q"]) is not int or inst["Q"] < 1:
        raise ValueError("Q")
    cands = [c for c in qualified(r) if catalog is None or c in catalog]
    if "REFINE" not in cands and "B2" not in cands and r["eps"] < 1e-9:
        return "EXACT_FALLBACK", {}
    if not cands:
        return "EXACT_FALLBACK", {}
    f = logical(inst)
    pred = {}
    for c in cands:
        if c == "REFINE" and f["U_REFINE"] is None:
            continue
        pred[c] = model.predict(inst, f, c)
    return min(pred, key=pred.get), pred


# ------------------------------------------------------------------ F2 graph

def graph_instance(split, idx, kind, n, U):
    if kind == "random":
        rng = R.Rng(SEED * 1_000_003 + 31 * idx)
        adj = [set() for _ in range(n)]
        edges = []
        while len(edges) < 2 * n:
            u, v = rng.next() % n, rng.next() % n
            if u != v and v not in adj[u]:
                adj[u].add(v)
                edges.append((u, v))
        u, v = edges[0]
    else:
        adj = X5.graph_topology(kind, n)
        u, v = 7, 8
    ups = [(u, v, k % 2 == 1) for k in range(U)]
    return dict(id="%s-g%d" % (split, idx), split=split, kind=kind, n=n, U=U, adj=adj, updates=ups)


def graph_sets():
    train = [graph_instance("train", i, kind, 64, U) for i, (kind, U) in enumerate(
        [(k, u) for k in ("local", "chain", "cycle") for u in (16, 64)])]
    held = [graph_instance("held", 100 + i, kind, 128, U) for i, (kind, U) in enumerate(
        [(k, u) for k in ("local", "chain", "cycle", "random") for u in (32, 128)])]
    return train, held


def run_graph(inst, mode):
    def go():
        g = X5.Graph(inst["adj"], mode)
        for up in inst["updates"]:
            g.update(*up)
        return g
    return tmed(go)


def probe_graph(inst):
    t0 = time.perf_counter_ns()
    objs, est = {}, {}
    for m in ("full", "affected", "delta"):
        s0 = time.perf_counter_ns()
        g = X5.Graph(inst["adj"], m)
        s1 = time.perf_counter_ns()
        for up in inst["updates"][:4]:
            g.update(*up)
        s2 = time.perf_counter_ns()
        objs[m] = g
        est[m] = (s1 - s0) + (s2 - s1) / 4 * inst["U"]
    best = min(est, key=est.get)
    g = objs[best]
    for up in inst["updates"][4:]:
        g.update(*up)
    return (time.perf_counter_ns() - t0) / 1e6, best, g.rows


# ------------------------------------------------------------------ invalidation scenario

def stream_scenario():
    n, H, w, eps, Qn, switch = 1024, 128, 8, 1e-3, 32, 16
    a = n // 2 - w // 2
    b = a + w - 1

    def req(q):
        cfg = ("H", 4) if q < switch else ("V", 3)
        return R.request(n, cfg, R.timing_data(n, 9000 + q), a, b, H, eps, [])

    reqs = [req(q) for q in range(Qn)]
    exact = [R.run_b1(r, "exact", R.new_ctr()) for r in reqs]

    def check(q, qi):
        return float(abs(F(q) - exact[qi])) <= eps

    def static(name):
        ok = True
        S = None
        t0 = time.perf_counter_ns()
        fallbacks = 0
        for i, r in enumerate(reqs):
            if name == "B2":
                if R.is_homogeneous(r):
                    if S is None:
                        S = R.b2_setup(r, "float", R.new_ctr())
                    q = R.b2_query(r, S, "float", R.new_ctr())
                else:
                    q = R.run_b1(r, "float", R.new_ctr())
                    fallbacks += 1
            elif name == "REFINE":
                q = R.run_refine(r, "float", R.new_ctr())["q"]
            else:
                q = R.run_b1(r, "float", R.new_ctr())
            ok &= check(q, i)
        return (time.perf_counter_ns() - t0) / 1e6, ok, fallbacks

    def resolve(model):
        ok, S, cur, sel_ms, switches, wasted = True, None, None, 0.0, 0, 0.0
        t0 = time.perf_counter_ns()
        for i, r in enumerate(reqs):
            if cur == "B2" and not R.is_homogeneous(r):
                cur = None
                S = None
                switches += 1
            if cur is None:
                inst = dict(req=r, Q=Qn - i, n=n, split="held")
                s0 = time.perf_counter_ns()
                cur, _ = resolve_select(model, inst)
                sel_ms += (time.perf_counter_ns() - s0) / 1e6
            if cur == "B2":
                if S is None:
                    S = R.b2_setup(r, "float", R.new_ctr())
                q = R.b2_query(r, S, "float", R.new_ctr())
            elif cur == "REFINE":
                q = R.run_refine(r, "float", R.new_ctr())["q"]
            elif cur == "B0":
                q = R.run_b0(r, "float", R.new_ctr())
            else:
                q = R.run_b1(r, "float", R.new_ctr())
            ok &= check(q, i)
        return (time.perf_counter_ns() - t0) / 1e6, ok, switches, sel_ms

    return reqs, static, resolve


# ------------------------------------------------------------------ negative controls

def negative_controls(model, train, held):
    res = {}

    def expect(name, fn):
        try:
            fn()
            res[name] = "NOT REJECTED"
        except ValueError:
            res[name] = "rejected"
        except Exception as e:
            res[name] = "wrong error " + type(e).__name__

    expect("fit on held-out instance", lambda: Model().fit([held[0]], {held[0]["id"]: {}}))
    bad = dict(held[0], req=dict(held[0]["req"], eps=float("nan")))
    expect("non-finite eps", lambda: resolve_select(model, bad))
    expect("Q zero", lambda: resolve_select(model, dict(held[0], Q=0)))
    expect("Q not int", lambda: resolve_select(model, dict(held[0], Q=2.5)))
    expect("unknown candidate in catalog", lambda: resolve_select(model, held[0], catalog=["B1", "B9"]))
    expect("empty catalog", lambda: resolve_select(model, held[0], catalog=[]))
    expect("invalid heat request", lambda: R.run_refine(dict(held[0]["req"], window=(5, 3)), "float", R.new_ctr()))
    return dict(results=res, ok=all(v == "rejected" for v in res.values()))


# ------------------------------------------------------------------ driver

def run():
    train, held = heat_sets()
    gtrain, gheld = graph_sets()
    disjoint = not ({i["id"] for i in train} & {i["id"] for i in held}) and \
        not ({i["sha"] for i in train} & {i["sha"] for i in held})
    mt = {i["id"]: measure_heat(i) for i in train}
    model = Model().fit(train, mt)
    # fixed baselines from training
    fixed_cands = ("B0", "B1", "REFINE")
    train_sum = {c: sum(mt[i["id"]][c]["total_ms"] for i in train) for c in fixed_cands}
    best_fixed = min(train_sum, key=train_sum.get)

    rows, viol, unq = [], 0, 0
    pol = {"RESOLVE": [], "always_exact": [], "best_fixed": [], "oracle": []}
    rel_err, rel_err_ev = [], []
    fallback_checks = []
    for inst in held:
        m = measure_heat(inst)
        r = inst["req"]
        s_t, (choice, pred) = tmed(lambda: resolve_select(model, inst))
        if choice not in m:
            unq += 1
            continue
        if not all(d["contract_ok"] for d in m.values()):
            viol += 1
        total_r = s_t + m[choice]["total_ms"]
        oracle = min(d["total_ms"] for d in m.values())
        pol["RESOLVE"].append(total_r / oracle)
        pol["always_exact"].append(m["B1"]["total_ms"] / oracle)
        pol["best_fixed"].append(m[best_fixed]["total_ms"] / oracle)
        pol["oracle"].append(1.0)
        for c, p in pred.items():
            e = abs(p - m[c]["total_ms"]) / m[c]["total_ms"]
            (rel_err_ev if inst["ev"] != "none" else rel_err).append(e)
        rows.append(dict(id=inst["id"], n=inst["n"], H=inst["H"], w=inst["w"], eps=inst["eps"],
                         fam=inst["fam"], Q=inst["Q"], ev=inst["ev"], choice=choice,
                         best=min(m, key=lambda c: m[c]["total_ms"]),
                         select_ms=s_t, regret=total_r / oracle,
                         totals_ms={c: d["total_ms"] for c, d in m.items()}))
    # fallback exercise: eps = 0 cannot be honoured by any float candidate -> exact B1
    fb_inst = heat_instance("held", 9001, 512, 64, 8, 0.0, "H", 4, "none", 9001)
    fchoice, _ = resolve_select(model, fb_inst)
    fb_q = R.run_b1(fb_inst["req"], "exact", R.new_ctr())
    fallback_ok = fchoice == "EXACT_FALLBACK" and fb_q == R.oracle_value(fb_inst["req"]) if False else \
        (fchoice == "EXACT_FALLBACK" and fb_q == R.oracle_value(fb_inst["req"]))

    # F2
    gm_train = {i["id"]: {m: run_graph(i, m)[0] for m in ("full", "affected", "delta")} for i in gtrain}
    gfixed_sum = {m: sum(gm_train[i["id"]][m] for i in gtrain) for m in ("full", "affected", "delta")}
    gbest = min(gfixed_sum, key=gfixed_sum.get)
    gpol = {"RESOLVE": [], "always_exact": [], "best_fixed": []}
    grows, gviol = [], 0
    for inst in gheld:
        meas = {}
        ref = None
        for m in ("full", "affected", "delta"):
            t, g = run_graph(inst, m)
            meas[m] = t
            if m == "full":
                ref = g.rows
            elif g.rows != ref:
                gviol += 1
        tp, best, rows_p = probe_graph(inst)
        if rows_p != ref:
            gviol += 1
        oracle = min(meas.values())
        gpol["RESOLVE"].append(tp / oracle)
        gpol["always_exact"].append(meas["full"] / oracle)
        gpol["best_fixed"].append(meas[gbest] / oracle)
        grows.append(dict(id=inst["id"], kind=inst["kind"], n=inst["n"], U=inst["U"], choice=best,
                          best=min(meas, key=meas.get), regret=tp / oracle, probe_total_ms=tp,
                          totals_ms=meas))

    # invalidation
    reqs, static, resolve = stream_scenario()
    t_b1, ok_b1, _ = static("B1")
    t_ref, ok_ref, _ = static("REFINE")
    t_b2, ok_b2, fb = static("B2")
    t_res, ok_res, switches, sel_ms = resolve(model)
    # switch-aware schedule from measured components
    n_, H_ = 1024, 128
    S = R.b2_setup(reqs[0], "float", R.new_ctr())
    ts, _ = tmed(lambda: R.b2_setup(reqs[0], "float", R.new_ctr()))
    tq2, _ = tmed(lambda: R.b2_query(reqs[0], S, "float", R.new_ctr()))
    tqr, _ = tmed(lambda: R.run_refine(reqs[20], "float", R.new_ctr()))
    schedule = ts + 16 * tq2 + 16 * tqr
    inval = dict(total_ms=dict(RESOLVE=t_res, static_B1=t_b1, static_REFINE=t_ref, static_B2_with_fallback=t_b2),
                 all_within_eps=dict(RESOLVE=ok_res, B1=ok_b1, REFINE=ok_ref, B2=ok_b2), reselections=switches,
                 selection_ms=sel_ms, static_b2_fallback_queries=fb, switch_aware_schedule_ms=schedule,
                 resolve_over_schedule=t_res / schedule)

    neg = negative_controls(model, train, held)
    summ = lambda xs: dict(geomean=geomean(xs), median=statistics.median(xs), worst=max(xs), n=len(xs))
    heat_s = {k: summ(v) for k, v in pol.items() if v}
    graph_s = {k: summ(v) for k, v in gpol.items()}
    pred = {
        "1_no_violations_no_unqualified": viol == 0 and unq == 0 and gviol == 0,
        "2_heat_regret": dict(geomean=heat_s["RESOLVE"]["geomean"], worst=heat_s["RESOLVE"]["worst"],
                              beats_always_exact=heat_s["RESOLVE"]["geomean"] < heat_s["always_exact"]["geomean"],
                              beats_best_fixed=heat_s["RESOLVE"]["geomean"] < heat_s["best_fixed"]["geomean"],
                              holds=heat_s["RESOLVE"]["geomean"] <= 1.25 and heat_s["RESOLVE"]["worst"] <= 2.0
                              and heat_s["RESOLVE"]["geomean"] < heat_s["always_exact"]["geomean"]
                              and heat_s["RESOLVE"]["geomean"] < heat_s["best_fixed"]["geomean"]),
        "3_model_median_rel_error": dict(no_events=statistics.median(rel_err),
                                         with_events=statistics.median(rel_err_ev) if rel_err_ev else None,
                                         holds=statistics.median(rel_err + rel_err_ev) <= 0.5),
        "4_graph_regret_le_1.5": dict(geomean=graph_s["RESOLVE"]["geomean"], holds=graph_s["RESOLVE"]["geomean"] <= 1.5),
        "5_invalidation_le_1.5x_schedule": dict(value=inval["resolve_over_schedule"],
                                                holds=inval["resolve_over_schedule"] <= 1.5),
        "6_error_larger_with_events": dict(
            holds=bool(rel_err_ev) and statistics.median(rel_err_ev) > statistics.median(rel_err)),
    }
    acceptance = dict(no_violations=viol == 0 and gviol == 0, no_unqualified=unq == 0,
                      disjoint_train_held=disjoint, fallback_correct=fallback_ok,
                      invalidation_correct=inval["all_within_eps"]["RESOLVE"] and switches >= 1,
                      negative_controls_ok=neg["ok"],
                      counts_match_protocol=(len(train) == 64 and len(held) == 128
                                             and len(gtrain) == 6 and len(gheld) == 8))
    acceptance["pass"] = all(acceptance.values())
    return dict(gate="X07", protocol="experiments/X07_PROTOCOL.md",
                environment=dict(python=sys.version, platform=platform.platform()),
                model=dict(theta_stencil_ms=model.ts, theta_validate_ms_per_cell=model.tv,
                           theta_b2_query_ms=model.qb, theta_b2_validate=model.qv, theta_b2_setup_ms=model.sb),
                best_fixed_on_training=dict(choice=best_fixed, training_totals_ms=train_sum),
                graph_best_fixed=dict(choice=gbest, totals_ms=gfixed_sum),
                heat_summary=heat_s, graph_summary=graph_s, heat_rows=rows, graph_rows=grows,
                fallback=dict(choice=fchoice, ok=fallback_ok), invalidation=inval,
                negative_controls=neg, counts=dict(heat_train=len(train), heat_held=len(held),
                                                   graph_train=len(gtrain), graph_held=len(gheld),
                                                   contract_violations=viol, graph_violations=gviol,
                                                   unqualified=unq),
                predictions=pred, acceptance=acceptance)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
