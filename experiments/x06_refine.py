"""X06 REL-REFINE: certified support truncation with online events and replay recovery.

Candidate (REFINE), baselines (B0 full, B1 exact cone, B2 cached Green's function) and the
harness for experiments/X06_PROTOCOL.md. The independent oracle is experiments/x06_oracle.py
and shares no code with this file. Standard library only.
"""
import hashlib
import json
import math
import platform
import statistics
import subprocess
import sys
import time
from copy import deepcopy
from fractions import Fraction as F

import x06_oracle as O

MASK = (1 << 64) - 1
SEED = 6006
CAP = 5_000_000
U = 2.0 ** -53
OUT = 1.0 + 2.0 ** -40


class Rng:
    """splitmix64: version-independent deterministic stream."""

    def __init__(self, seed):
        self.s = seed & MASK

    def next(self):
        self.s = (self.s + 0x9E3779B97F4A7C15) & MASK
        z = self.s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
        return z ^ (z >> 31)


class Infeasible(Exception):
    pass


class Detected(Exception):
    """Raised by the mutation-power runs at the first failed check."""


def isint(x):
    return type(x) is int


# ---------------------------------------------------------------- request validation

def validate(r):
    def need(ok, msg):
        if not ok:
            raise ValueError(msg)

    need(type(r) is dict, "request must be a dict")
    allowed = {"n", "p", "p_right", "q", "u0", "window", "H", "eps", "events", "observable"}
    need(set(r) - allowed == set(), "unknown field")
    for k in ("n", "p", "q", "u0", "window", "H", "eps", "events", "observable"):
        need(k in r, "missing field " + k)
    n, H, q = r["n"], r["H"], r["q"]
    need(isint(n) and n >= 1, "n")
    need(isint(H) and H >= 1, "horizon")
    need(n * H <= CAP, "size cap")
    need(isint(q) and q >= 2, "q")
    p = r["p"]
    need(type(p) is list and len(p) == n and all(isint(x) and x >= 1 and 2 * x <= q for x in p),
         "coefficient must satisfy 0 < lambda <= 1/2")
    need("p_right" not in r or r["p_right"] == p, "asymmetric coefficients unsupported")
    u0 = r["u0"]
    need(type(u0) is list and len(u0) == n and all(isint(x) and abs(x) <= 2 ** 20 for x in u0), "state")
    w = r["window"]
    need(type(w) in (tuple, list) and len(w) == 2 and all(isint(x) for x in w)
         and 0 <= w[0] <= w[1] <= n - 1, "window")
    e = r["eps"]
    need(type(e) in (int, float) and math.isfinite(e) and e >= 0, "eps")
    ev = r["events"]
    need(type(ev) is list and len(ev) <= 1000, "events")
    for x in ev:
        need(type(x) is tuple and len(x) == 3 and all(isint(y) for y in x)
             and 0 <= x[0] <= H - 1 and 0 <= x[1] <= n - 1 and abs(x[2]) <= 2 ** 40, "event")
    need(r["observable"] == "window_mean", "unsupported observable")


def new_ctr():
    return dict(cell_updates=0, setup_reads=0, active_max=0, guard_evals=0, tail_terms=0,
                replays=0, replay_updates=0, setup_ops=0, query_ops=0)


# ---------------------------------------------------------------- certificate

def exit_p(n, a, b, rho, m):
    x = rho + 1
    if x > m:
        return 0.0
    s = (1 if a - rho - 1 >= 0 else 0) + (1 if b + rho + 1 <= n - 1 else 0)
    return s * math.exp(-x * x / (2.0 * m))


def hit_p(d, m):
    return 0.0 if d > m else math.exp(-d * d / (2.0 * m))


def bound(r, M0, events, rho, mode, with_round, ctr):
    n, H = r["n"], r["H"]
    a, b = r["window"]
    ctr["guard_evals"] += 1
    ctr["tail_terms"] += 1
    tot = M0 * exit_p(n, a, b, rho, H)
    lo, hi = max(0, a - rho), min(n - 1, b + rho)
    s_amp = 0.0
    for t, j, A in events:
        ctr["tail_terms"] += 1
        amp = abs(A) / 64.0
        m = H - t
        d = a - j if j < a else (j - b if j > b else 0)
        h = hit_p(d, m)
        term = min(exit_p(n, a, b, rho, m), h) if lo <= j <= hi else h
        tot += amp * term
        s_amp += amp
    if mode == "float" and with_round:
        mmax = 2.0 * (M0 + s_amp)
        tot += 5 * U * mmax * H + (b - a + 2) * U * mmax
    return tot * OUT


def smallest_rho(r, M0, events, lowest, target, mode, with_round, ctr):
    H = r["H"]
    if lowest > H or bound(r, M0, events, H, mode, with_round, ctr) > target:
        return None
    lo, hi = lowest, H
    while lo < hi:
        mid = (lo + hi) // 2
        if bound(r, M0, events, mid, mode, with_round, ctr) <= target:
            hi = mid
        else:
            lo = mid + 1
    return lo


# ---------------------------------------------------------------- evolution

def coeffs(r, mode):
    q, p = r["q"], r["p"]
    if mode == "exact":
        return list(p), [q - 2 * x for x in p]
    return [x / q for x in p], [(q - 2 * x) / q for x in p]


def evolve(r, mode, rho, cone, ctr, batches=None, reveal=None):
    """Evolve on region R(rho) (whole domain if rho is None), optionally restricted to the
    dependence cone. Events come from batches {t: [(j, A)]}; reveal(t) may abort the pass."""
    n, H, q = r["n"], r["H"], r["q"]
    a, b = r["window"]
    v = r["u0"]
    exact = mode == "exact"
    A, C = coeffs(r, mode)
    zero = 0 if exact else 0.0
    cur = [zero] * (n + 2)
    nxt = [zero] * (n + 2)
    rl, rh = (0, n - 1) if rho is None else (max(0, a - rho), min(n - 1, b + rho))
    vl, vh = (max(rl, a - H), min(rh, b + H)) if cone else (rl, rh)
    for j in range(vl, vh + 1):
        cur[j + 1] = v[j] if exact else v[j] / 64.0
    ctr["setup_reads"] += vh - vl + 1
    qt = 1
    for t in range(H):
        if reveal is not None and not reveal(t):
            return None
        if batches:
            for j, Ae in batches.get(t, ()):
                if vl <= j <= vh:
                    cur[j + 1] += Ae * qt if exact else Ae / 64.0
        rad = H - t - 1
        nl, nh = (max(rl, a - rad), min(rh, b + rad)) if cone else (rl, rh)
        for i in range(nl, nh + 1):
            nxt[i + 1] = A[i] * cur[i] + C[i] * cur[i + 1] + A[i] * cur[i + 2]
        ctr["cell_updates"] += nh - nl + 1
        ctr["active_max"] = max(ctr["active_max"], nh - nl + 1)
        cur, nxt = nxt, cur
        vl, vh = nl, nh
        if exact:
            qt *= q
    s = sum(cur[a + 1:b + 2])
    return F(s, (b - a + 1) * 64 * q ** H) if exact else s / (b - a + 1)


def by_time(events):
    d = {}
    for t, j, A in events:
        d.setdefault(t, []).append((j, A))
    return d


def run_b0(r, mode, ctr):
    validate(r)
    return evolve(r, mode, None, False, ctr, by_time(r["events"]))


def run_b1(r, mode, ctr):
    validate(r)
    return evolve(r, mode, None, True, ctr, by_time(r["events"]))


def run_refine(r, mode, ctr):
    """Online REFINE. Returns dict(q, B, rho0, rho, replays); raises Infeasible."""
    validate(r)
    n, H = r["n"], r["H"]
    a, b = r["window"]
    eps = float(r["eps"])
    lo, hi = max(0, a - H), min(n - 1, b + H)
    M0 = max(abs(x) for x in r["u0"][lo:hi + 1]) / 64.0
    ctr["setup_reads"] += hi - lo + 1
    rho = smallest_rho(r, M0, [], 0, eps / 2.0, mode, False, ctr)
    if bound(r, M0, [], rho, mode, True, ctr) > eps:
        rho = smallest_rho(r, M0, [], 0, eps, mode, True, ctr)
        if rho is None:
            raise Infeasible("contract infeasible at start")
    rho0 = rho
    stream = sorted(r["events"], key=lambda e: e[0])
    known, known_by_t = [], {}
    state = {"revealed": -1}
    while True:
        before = ctr["cell_updates"]

        def reveal(t, rho=rho):
            if t <= state["revealed"]:
                return True
            state["revealed"] = t
            batch = [e for e in stream if e[0] == t]
            if batch:
                known.extend(batch)
                known_by_t[t] = [(j, A) for _, j, A in batch]
                if bound(r, M0, known, rho, mode, True, ctr) > eps:
                    return False
            return True

        q = evolve(r, mode, rho, True, ctr, known_by_t, reveal)
        if q is not None:
            break
        ctr["replays"] += 1
        ctr["replay_updates"] += ctr["cell_updates"] - before
        nxt = smallest_rho(r, M0, known, rho + 1, eps, mode, True, ctr)
        if nxt is None:
            raise Infeasible("contract infeasible after event")
        rho = nxt
    B = bound(r, M0, known, rho, mode, True, ctr)
    if B > eps:
        raise AssertionError("accepted bound exceeds eps")
    return dict(q=q, B=B, rho0=rho0, rho=rho, replays=ctr["replays"])


# ---------------------------------------------------------------- B2: cached Green's function

def is_homogeneous(r):
    return len(set(r["p"])) == 1


def b2_setup(r, mode, ctr):
    if not is_homogeneous(r):
        raise ValueError("B2 unsupported for heterogeneous coefficients")
    n, H, q = r["n"], r["H"], r["q"]
    a, b = r["window"]
    p0 = r["p"][0]
    exact = mode == "exact"
    cA, cC = (p0, q - 2 * p0) if exact else (p0 / q, (q - 2 * p0) / q)
    zero = 0 if exact else 0.0
    K = [[1 if exact else 1.0]]
    for m in range(H):
        prev = K[-1]
        new = [zero] * (2 * m + 3)
        for k, val in enumerate(prev):
            new[k] += cA * val
            new[k + 1] += cC * val
            new[k + 2] += cA * val
        ctr["setup_ops"] += 3 * len(prev)
        K.append(new)
    step = 2 * (n + 1)
    z = [zero] * n
    KH = K[H]
    for i in range(a, b + 1):
        for d in range(-H, H + 1):
            val = KH[d + H]
            for k in kr(i + d - (n - 1), i + d, step):
                z[i + d - k * step] += val
            for k in kr(i + 2 + d, i + 2 + d + n - 1, step):
                z[k * step - i - 2 - d] -= val
            ctr["setup_ops"] += 2
    return dict(K=K, z=z)


def kr(lo, hi, step):
    """Integers k with lo <= k*step <= hi."""
    return range(-((-lo) // step), hi // step + 1)


def b2_query(r, S, mode, ctr):
    validate(r)
    n, H, q = r["n"], r["H"], r["q"]
    a, b = r["window"]
    exact = mode == "exact"
    v, z = r["u0"], S["z"]
    cl, ch = max(0, a - H), min(n - 1, b + H)
    acc = sum(z[j] * v[j] for j in range(cl, ch + 1)) if exact else \
        sum(z[j] * (v[j] / 64.0) for j in range(cl, ch + 1))
    ctr["query_ops"] += ch - cl + 1
    w = b - a + 1
    if exact:
        total = F(acc, w * 64 * q ** H)
    else:
        total = acc / w
    step = 2 * (n + 1)
    for t, j, A in r["events"]:
        m = H - t
        Km = S["K"][m]
        zz = 0 if exact else 0.0
        for i in range(a, b + 1):
            for k in kr(-m - (j - i), m - (j - i), step):
                zz += Km[j - i + k * step + m]
            for k in kr(-m + j + i + 2, m + j + i + 2, step):
                zz -= Km[-j - i - 2 + k * step + m]
            ctr["query_ops"] += 2
        total += F(A * zz, 64 * w * q ** m) if exact else (A / 64.0) * zz / w
    return total


# ---------------------------------------------------------------- case generation

def side_pos(n, a, b, d):
    pos = a - d if a > n - 1 - b else b + d
    return min(max(pos, 0), n - 1)


def gen_u0(kind, n, a, b, H, rng):
    if kind == "tri":
        return [abs((3 * j) % 128 - 64) - 32 for j in range(n)]
    if kind == "noise":
        return [rng.next() % 129 - 64 for _ in range(n)]
    if kind == "step":
        return [64 if j < n // 2 else 0 for j in range(n)]
    if kind == "edge_spike":
        v = [0] * n
        v[side_pos(n, a, b, (H + 1) // 2)] = 64
        return v
    raise ValueError(kind)


def gen_events(kind, n, a, b, H, rng):
    if kind == "none":
        return []
    if kind == "small":
        ev = []
        for k in range(3):
            t = min(H - 1, (k + 1) * H // 4)
            j = rng.next() % n
            A = rng.next() % 17 - 8
            ev.append((t, j, A))
        return ev
    if kind == "rare_near":
        return [(min(H - 1, H // 4), side_pos(n, a, b, (2 * H + 4) // 5), 64000)]
    if kind == "rare_far":
        return [(0, 0 if a > n - 1 - b else n - 1, 64000)]
    if kind == "rare_adv":
        return [(H // 4, side_pos(n, a, b, H // 5 + 8), 64_000_000)]
    raise ValueError(kind)


def gen_coeffs(cfg, n):
    fam, par = cfg
    if fam == "H":
        return [1] * n, par
    rng = Rng(SEED * 1_000_003 + 900_000 + par)
    return [1 + rng.next() % 4 for _ in range(n)], 8


def request(n, cfg, v, a, b, H, eps, events):
    p, q = gen_coeffs(cfg, n)
    return dict(n=n, p=p, q=q, u0=v, window=(a, b), H=H, eps=eps, events=list(events),
                observable="window_mean")


def oracle_value(r):
    n, q = r["n"], r["q"]
    lam = [F(x, q) for x in r["p"]]
    u0 = [F(x, 64) for x in r["u0"]]
    ev = [(t, j, F(A, 64)) for t, j, A in r["events"]]
    return O.evolve(n, lam, u0, r["window"][0], r["window"][1], r["H"], ev)


def b1_updates(n, a, b, H):
    return sum(min(n - 1, b + (H - t - 1)) - max(0, a - (H - t - 1)) + 1 for t in range(H))


# ---------------------------------------------------------------- correctness tiers

class Acc:
    def __init__(self):
        self.d = dict(cases=0, baseline_checks=0, refine_exact_checks=0, refine_float_checks=0,
                      float_infeasible_expected=0, failures=[], b0_updates=0, b1_updates=0,
                      refine_exact_updates=0, refine_float_updates=0, replays=0, replay_updates=0,
                      eps0_cases=0, eps0_equal_b1=0, eps0_less_b1=0, eps0_more_b1=0, rare_near_cases=0, rare_near_replayed=0,
                      accounting_checks=0, paths_checks=0)
        self.ratios = []
        self.h = hashlib.sha256()
        self.stop = False

    def fail(self, what, **kw):
        if self.stop:
            raise Detected(what)
        if len(self.d["failures"]) < 20:
            self.d["failures"].append(dict(what=what, **kw))
        self.d.setdefault("failure_count", 0)
        self.d["failure_count"] += 1


def check_baselines(r, qo, acc, tag):
    n, H = r["n"], r["H"]
    a, b = r["window"]
    c0, c1 = new_ctr(), new_ctr()
    if run_b0(r, "exact", c0) != qo:
        acc.fail("B0 != oracle", tag=tag)
    if run_b1(r, "exact", c1) != qo:
        acc.fail("B1 != oracle", tag=tag)
    acc.d["baseline_checks"] += 2
    if c0["cell_updates"] != n * H or c1["cell_updates"] != b1_updates(n, a, b, H):
        acc.fail("accounting identity", tag=tag)
    acc.d["accounting_checks"] += 2
    if is_homogeneous(r):
        cs = new_ctr()
        S = b2_setup(r, "exact", cs)
        if b2_query(r, S, "exact", cs) != qo:
            acc.fail("B2 != oracle", tag=tag)
        acc.d["baseline_checks"] += 1
    acc.d["b0_updates"] += c0["cell_updates"]
    acc.d["b1_updates"] += c1["cell_updates"]
    return c1["cell_updates"]


def check_refine(r, qo, acc, tag, b1u, with_float=True):
    eps = r["eps"]
    ctr = new_ctr()
    try:
        res = run_refine(r, "exact", ctr)
    except Infeasible:
        acc.fail("exact infeasible", tag=tag)
        return
    err = abs(res["q"] - qo)
    if not (err <= F(res["B"]) and res["B"] <= eps):
        acc.fail("exact bound violated", tag=tag, err=float(err), B=res["B"], eps=eps)
    acc.d["refine_exact_checks"] += 1
    acc.d["refine_exact_updates"] += ctr["cell_updates"]
    acc.d["replays"] += ctr["replays"]
    acc.d["replay_updates"] += ctr["replay_updates"]
    if err > 0:
        acc.ratios.append(res["B"] / float(err))
    if eps == 0:
        acc.d["eps0_cases"] += 1
        acc.d["eps0_equal_b1"] += int(ctr["cell_updates"] == b1u)
        acc.d["eps0_less_b1"] += int(ctr["cell_updates"] < b1u)
        acc.d["eps0_more_b1"] += int(ctr["cell_updates"] > b1u)
    if not with_float:
        return
    cf = new_ctr()
    try:
        rf = run_refine(r, "float", cf)
    except Infeasible:
        M0 = max(abs(x) for x in r["u0"][max(0, r["window"][0] - r["H"]):min(r["n"] - 1, r["window"][1] + r["H"]) + 1]) / 64.0
        if bound(r, M0, sorted(r["events"], key=lambda e: e[0]), r["H"], "float", True, new_ctr()) <= eps:
            acc.fail("float infeasible but feasible", tag=tag)
        acc.d["float_infeasible_expected"] += 1
        return
    errf = abs(F(rf["q"]) - qo)
    if not (errf <= F(rf["B"]) and rf["B"] <= eps):
        acc.fail("float bound violated", tag=tag, err=float(errf), B=rf["B"], eps=eps)
    acc.d["refine_float_checks"] += 1
    acc.d["refine_float_updates"] += cf["cell_updates"]


def tier_a(stop=False):
    acc = Acc()
    acc.stop = stop
    base = 0
    cfgs = [("H", 4), ("H", 3), ("H", 2), ("V", 1)]
    for n in (9, 12):
        for a in range(n):
            for b in range(a, n):
                for H in range(1, 7):
                    for cfg in cfgs:
                        for evk in ("none", "small"):
                            base += 1
                            rng = Rng(SEED * 1_000_003 + base * 8)
                            v = gen_u0("noise", n, a, b, H, rng)
                            ev = gen_events(evk, n, a, b, H, Rng(SEED * 1_000_003 + base * 8 + 1))
                            r = request(n, cfg, v, a, b, H, 0.0, ev)
                            acc.h.update(json.dumps(r, sort_keys=True).encode())
                            qo = oracle_value(r)
                            tag = dict(tier="A", base=base)
                            b1u = check_baselines(r, qo, acc, tag)
                            if evk == "none" and H <= 4:
                                lam = [F(x, r["q"]) for x in r["p"]]
                                pv = O.by_paths(n, lam, [F(x, 64) for x in r["u0"]], a, b, H, [])
                                acc.d["paths_checks"] += 1
                                if pv != qo:
                                    acc.fail("oracle != path enumeration", tag=tag)
                            for eps in (0.0, 0.1, 1.0):
                                acc.d["cases"] += 1
                                r2 = dict(r, eps=eps)
                                check_refine(r2, qo, acc, tag, b1u)
    return acc


def tier_b():
    acc = Acc()
    base = 100_000
    for n, H in ((64, 40), (160, 100)):
        wins = [(0, 0), (n // 2 - 1, n // 2 + 2), (n - 16, n - 1)]
        for a, b in wins:
            for cfg in (("H", 4), ("V", 2)):
                for dk in ("tri", "noise", "step", "edge_spike"):
                    for evk in ("none", "small", "rare_near", "rare_far"):
                        base += 1
                        v = gen_u0(dk, n, a, b, H, Rng(SEED * 1_000_003 + base * 8))
                        ev = gen_events(evk, n, a, b, H, Rng(SEED * 1_000_003 + base * 8 + 1))
                        r = request(n, cfg, v, a, b, H, 0.0, ev)
                        acc.h.update(json.dumps(r, sort_keys=True).encode())
                        qo = oracle_value(r)
                        tag = dict(tier="B", base=base, n=n, H=H, w=(a, b), cfg=cfg, data=dk, ev=evk)
                        b1u = check_baselines(r, qo, acc, tag)
                        for eps in (0.0, 1e-6, 1e-3, 1e-1):
                            acc.d["cases"] += 1
                            r2 = dict(r, eps=eps)
                            c = new_ctr()
                            try:
                                run_refine(r2, "exact", c)
                            except Infeasible:
                                pass
                            if evk == "rare_near" and eps <= 1e-3:
                                acc.d["rare_near_cases"] += 1
                                acc.d["rare_near_replayed"] += int(c["replays"] >= 1)
                            check_refine(r2, qo, acc, dict(tag, eps=eps), b1u)
    return acc


def tier_c(stop=False):
    acc = Acc()
    acc.stop = stop
    base = 200_000
    n = 9
    cfgs = [("H", 4), ("H", 3), ("H", 2), ("V", 1)]
    for a in range(n):
        for b in range(a, min(n, a + 3)):
            for H in (2, 4, 6):
                for cfg in cfgs:
                    for t in sorted({0, H // 2, H - 1}):
                        for j in range(n):
                            base += 1
                            r = request(n, cfg, [0] * n, a, b, H, 0.0, [(t, j, 64)])
                            acc.h.update(json.dumps(r, sort_keys=True).encode())
                            qo = oracle_value(r)
                            tag = dict(tier="C", base=base)
                            b1u = check_baselines(r, qo, acc, tag)
                            for eps in (0.0, 0.1, 1.0):
                                acc.d["cases"] += 1
                                check_refine(dict(r, eps=eps), qo, acc, tag, b1u)
    return acc


def mutation_power():
    """Each deliberately weakened implementation must be caught by the checks."""
    g = globals()
    keep = {k: g[k] for k in ("exit_p", "hit_p", "bound", "by_time")}

    def m1():
        g["exit_p"] = lambda *a: keep["exit_p"](*a) * 1e-3

    def m2():
        g["hit_p"] = lambda d, m: keep["hit_p"](d, m) * 1e-3

    def m3():
        g["bound"] = lambda r, M0, events, rho, mode, wr, ctr: keep["bound"](r, M0, [], rho, mode, wr, ctr)

    def m4():
        g["by_time"] = lambda events: {}

    def m5():
        def one_sided(n, a, b, rho, m):
            x = rho + 1
            if x > m:
                return 0.0
            s = min(1, (1 if a - rho - 1 >= 0 else 0) + (1 if b + rho + 1 <= n - 1 else 0))
            return s * math.exp(-x * x / (2.0 * m))
        g["exit_p"] = one_sided

    out = {}
    for name, patch, runner in (("M1_exit_x1e-3", m1, tier_a), ("M2_hit_x1e-3", m2, tier_c),
                                ("M3_events_ignored_in_bound", m3, tier_c),
                                ("M4_events_dropped_in_baselines", m4, tier_c),
                                ("M5_exit_one_sided_only", m5, tier_a)):
        patch()
        try:
            runner(stop=True)
            out[name] = "NOT DETECTED"
        except Detected as e:
            out[name] = "detected: " + str(e)
        finally:
            g.update(keep)
    return dict(results=out, ok=all(v.startswith("detected") for v in out.values()))


def lemma_checks():
    bad, count = [], 0
    for lam in (F(1, 4), F(1, 3), F(1, 2)):
        for m in range(1, 21):
            for x in range(1, m + 2):
                two = O.exit_probability(lam, x, m, True)
                one = O.exit_probability(lam, x, m, False)
                cap2 = F(exit_p(100, 40, 60, x - 1, m) * OUT)
                capbase = F((math.exp(-x * x / (2.0 * m)) if x <= m else 0.0) * OUT)
                count += 2
                if x > m:
                    if two != 0 or one != 0:
                        bad.append(("exit nonzero beyond reach", str(lam), m, x))
                if two > 2 * capbase or one > capbase or two > cap2:
                    bad.append(("exit bound", str(lam), m, x))
            for d in range(0, m + 2):
                tail = O.endpoint_tail(lam, d, m)
                count += 1
                if tail > F(hit_p(d, m) * OUT):
                    bad.append(("endpoint bound", str(lam), m, d))
    return dict(checks=count, violations=bad[:10], violation_count=len(bad))


def negative_controls():
    base = request(12, ("V", 1), [1] * 12, 3, 5, 4, 0.1, [(1, 4, 3)])
    muts = {
        "lambda zero": lambda r: r["p"].__setitem__(0, 0),
        "lambda above half": lambda r: r["p"].__setitem__(0, 5),
        "asymmetric": lambda r: r.__setitem__("p_right", [1] * 12),
        "empty window": lambda r: r.__setitem__("window", (5, 3)),
        "window out of range": lambda r: r.__setitem__("window", (3, 12)),
        "horizon zero": lambda r: r.__setitem__("H", 0),
        "horizon non-integer": lambda r: r.__setitem__("H", 2.5),
        "negative eps": lambda r: r.__setitem__("eps", -1.0),
        "nan eps": lambda r: r.__setitem__("eps", float("nan")),
        "event bad time": lambda r: r.__setitem__("events", [(4, 1, 1)]),
        "event bad cell": lambda r: r.__setitem__("events", [(0, 12, 1)]),
        "event bad amp": lambda r: r.__setitem__("events", [(0, 1, 1.5)]),
        "gradient observable": lambda r: r.__setitem__("observable", "gradient"),
        "max observable": lambda r: r.__setitem__("observable", "max"),
        "size cap": lambda r: (r.__setitem__("n", 5001), r.__setitem__("H", 1000)),
        "bool as int": lambda r: r.__setitem__("H", True),
        "unknown field": lambda r: r.__setitem__("extra", 1),
    }
    results = {}
    for name, mut in muts.items():
        r = deepcopy(base)
        mut(r)
        snap = deepcopy(r)
        try:
            run_refine(r, "exact", new_ctr())
            results[name] = "NOT REJECTED"
        except ValueError:
            results[name] = "rejected" if r == snap else "MUTATED"
        except Exception as e:  # any other failure is a defect
            results[name] = "wrong error " + type(e).__name__
    r = dict(base, eps=0.0)
    try:
        run_refine(r, "float", new_ctr())
        results["float eps=0"] = "NOT REPORTED"
    except Infeasible:
        results["float eps=0"] = "infeasible reported"
    r = dict(base, p=[1] * 6 + [2] * 6, q=8)
    try:
        b2_setup(r, "exact", new_ctr())
        results["B2 heterogeneous"] = "NOT REJECTED"
    except ValueError:
        results["B2 heterogeneous"] = "rejected"
    ok = all(v in ("rejected", "infeasible reported") for v in results.values())
    return dict(results=results, ok=ok, count=len(results))


# ---------------------------------------------------------------- timing

def timing_data(n, seed):
    rng = Rng(SEED * 1_000_003 + seed)
    return [(abs((3 * j) % 128 - 64) - 32) + (rng.next() % 17 - 8) for j in range(n)]


def scenarios():
    n = 4096
    c = n // 2
    return [
        dict(name="S1_V_H128", n=n, cfg=("V", 3), H=128, win=(c - 4, c + 3), eps=1e-3, ev="none"),
        dict(name="S2_V_H512", n=n, cfg=("V", 3), H=512, win=(c - 4, c + 3), eps=1e-3, ev="none"),
        dict(name="S3_H_H512_B2", n=n, cfg=("H", 4), H=512, win=(c - 4, c + 3), eps=1e-3, ev="none", b2=True),
        dict(name="S4_V_H512_rare_near", n=n, cfg=("V", 3), H=512, win=(c - 4, c + 3), eps=1e-3, ev="rare_near"),
        dict(name="S5_dense_control_H128", n=n, cfg=("V", 3), H=128, win=(0, n - 1), eps=1e-3, ev="none"),
        dict(name="S6_V_H512_rare_adversarial", n=n, cfg=("V", 3), H=512, win=(c - 4, c + 3), eps=1e-3,
             ev="rare_adv"),
    ]


def med(xs):
    return statistics.median(xs)


def timing(reps=5):
    out = []
    for sc in scenarios():
        n, H = sc["n"], sc["H"]
        a, b = sc["win"]
        v = timing_data(n, 777)
        ev = gen_events(sc["ev"], n, a, b, H, Rng(SEED * 1_000_003 + 778))
        r = request(n, sc["cfg"], v, a, b, H, sc["eps"], ev)
        sha = hashlib.sha256(json.dumps(r, sort_keys=True).encode()).hexdigest()
        qref = run_b1(r, "exact", new_ctr())
        names = ["B0", "B1", "REFINE"] + (["B2"] if sc.get("b2") else [])
        times = {k: [] for k in names}
        setup_t = []
        counts, results = {}, {}
        for rep in range(reps):
            order = names[rep % len(names):] + names[:rep % len(names)]
            for name in order:
                ctr = new_ctr()
                t0 = time.perf_counter_ns()
                if name == "B0":
                    q = run_b0(r, "float", ctr)
                elif name == "B1":
                    q = run_b1(r, "float", ctr)
                elif name == "REFINE":
                    res = run_refine(r, "float", ctr)
                    q = res["q"]
                else:
                    t1 = time.perf_counter_ns()
                    S = b2_setup(r, "float", ctr)
                    t2 = time.perf_counter_ns()
                    q = b2_query(r, S, "float", ctr)
                    t0 = t2
                    setup_t.append((t2 - t1) / 1e6)
                times[name].append((time.perf_counter_ns() - t0) / 1e6)
                counts[name] = dict(ctr)
                results[name] = q
                if name == "REFINE":
                    counts[name].update(rho0=res["rho0"], rho=res["rho"], B=res["B"])
        s_amp = sum(abs(e[2]) for e in ev) / 64.0
        M0 = max(abs(x) for x in v[max(0, a - H):min(n - 1, b + H) + 1]) / 64.0
        mmax = 2.0 * (M0 + s_amp)
        round_b = (5 * U * mmax * H + (b - a + 2) * U * mmax) * OUT
        checks = {}
        for name in names:
            err = abs(F(results[name]) - qref)
            tol = counts["REFINE"]["B"] if name == "REFINE" else \
                (1e-9 * (1 + M0 + s_amp) if name == "B2" else round_b)
            checks[name] = dict(error=float(err), tolerance=tol, ok=bool(err <= F(tol)))
        row = dict(scenario=sc["name"], request_sha256=sha, n=n, H=H, window=[a, b], eps=sc["eps"],
                   events=sc["ev"], median_ms={k: med(t) for k, t in times.items()},
                   counts=counts, verification=checks)
        if "B2" in names:
            row["b2_setup_ms_median"] = med(setup_t)
            qr, qb = row["median_ms"]["REFINE"], row["median_ms"]["B2"]
            row["break_even_queries_vs_refine"] = (math.ceil(med(setup_t) / (qr - qb)) if qr > qb else None)
        row["updates_refine_over_b1"] = counts["REFINE"]["cell_updates"] / counts["B1"]["cell_updates"]
        row["updates_b0_over_refine"] = counts["B0"]["cell_updates"] / counts["REFINE"]["cell_updates"]
        row["time_b1_over_refine"] = row["median_ms"]["B1"] / row["median_ms"]["REFINE"]
        out.append(row)
    return out


# ---------------------------------------------------------------- driver

def commit():
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                              cwd=__file__.rsplit("x06_refine.py", 1)[0] or ".").stdout.strip()
    except Exception:
        return "unknown"


def run(skip_timing=False):
    hand = O.hand_checks()
    lem = lemma_checks()
    neg = negative_controls()
    mut = mutation_power()
    ta = tier_a()
    tb = tier_b()
    tc = tier_c()
    tim = [] if skip_timing else timing()

    def summ(acc):
        d = dict(acc.d)
        d["input_sha256"] = acc.h.hexdigest()
        d["median_bound_over_error"] = statistics.median(acc.ratios) if acc.ratios else None
        d["ratio_samples"] = len(acc.ratios)
        d["share_ratio_ge_10"] = (sum(1 for x in acc.ratios if x >= 10) / len(acc.ratios)) if acc.ratios else None
        return d

    sa, sb, sc = summ(ta), summ(tb), summ(tc)
    fails = sum(x.get("failure_count", 0) for x in (sa, sb, sc))
    timing_ok = all(all(c["ok"] for c in row["verification"].values()) for row in tim)
    acceptance = dict(
        hand_checks=all(ok for _, ok in hand),
        oracle_matches_path_enumeration=sa["paths_checks"] == 1968,
        tier_a_cases=sa["cases"], tier_b_cases=sb["cases"], tier_c_cases=sc["cases"],
        counts_match_protocol=(sa["cases"] == 17712 and sb["cases"] == 768 and sc["cases"] == 20736),
        lemma_ok=lem["violation_count"] == 0,
        negative_controls_ok=neg["ok"],
        mutants_detected=mut["ok"],
        no_bound_violations=fails == 0,
        timing_verification_ok=timing_ok)
    acceptance["pass"] = all(v for k, v in acceptance.items() if isinstance(v, bool))
    pred = {}
    pred["1_zero_violations_and_baselines_equal_oracle"] = fails == 0
    pred["2_median_bound_over_error_ge_10"] = dict(
        tier_a=sa["median_bound_over_error"], tier_b=sb["median_bound_over_error"],
        tier_c=sc["median_bound_over_error"],
        holds=all((x["median_bound_over_error"] or 0) >= 10 for x in (sa, sb)))
    by = {row["scenario"]: row for row in tim}
    if by:
        s2, s3, s4, s5, s6 = (by[k] for k in ("S2_V_H512", "S3_H_H512_B2", "S4_V_H512_rare_near",
                                              "S5_dense_control_H128", "S6_V_H512_rare_adversarial"))
        pred["3_updates_refine_le_half_b1_and_b0_ge_5x"] = dict(
            refine_over_b1=s2["updates_refine_over_b1"], b0_over_refine=s2["updates_b0_over_refine"],
            holds=s2["updates_refine_over_b1"] <= 0.5 and s2["updates_b0_over_refine"] >= 5)
        pred["4_time_b1_over_refine_ge_2"] = dict(value=s2["time_b1_over_refine"],
                                                  holds=s2["time_b1_over_refine"] >= 2)
        one_q_b2 = s3["b2_setup_ms_median"] + s3["median_ms"]["B2"]
        pred["5_b2_per_query_faster_single_query_refine_faster_breakeven_le_40"] = dict(
            per_query_b2_ms=s3["median_ms"]["B2"], per_query_refine_ms=s3["median_ms"]["REFINE"],
            single_query_b2_ms=one_q_b2, break_even=s3["break_even_queries_vs_refine"],
            holds=(s3["median_ms"]["B2"] < s3["median_ms"]["REFINE"] and s3["median_ms"]["REFINE"] < one_q_b2
                   and s3["break_even_queries_vs_refine"] is not None
                   and s3["break_even_queries_vs_refine"] <= 40))
        pred["6_rare_near_replay_ge_90pct_and_cheaper_than_b1_in_half"] = dict(
            tier_b_rare_near_cases=sb["rare_near_cases"], replayed=sb["rare_near_replayed"],
            share=(sb["rare_near_replayed"] / sb["rare_near_cases"]) if sb["rare_near_cases"] else None,
            s4_refine_cheaper_than_b1=s4["median_ms"]["REFINE"] < s4["median_ms"]["B1"],
            s6_replays=s6["counts"]["REFINE"]["replays"],
            s6_refine_over_b1_updates=s6["updates_refine_over_b1"],
            s6_replay_updates=s6["counts"]["REFINE"]["replay_updates"],
            holds=bool(sb["rare_near_cases"]) and sb["rare_near_replayed"] / sb["rare_near_cases"] >= 0.9
            and s4["median_ms"]["REFINE"] < s4["median_ms"]["B1"])
        pred["7_eps0_equals_b1_and_dense_control_equal"] = dict(
            tier_a=[sa["eps0_equal_b1"], sa["eps0_cases"]], tier_b=[sb["eps0_equal_b1"], sb["eps0_cases"]],
            tier_c=[sc["eps0_equal_b1"], sc["eps0_cases"]],
            tier_c_less_more=[sc["eps0_less_b1"], sc["eps0_more_b1"]],
            holds_on_data_tiers_a_b=all(x["eps0_equal_b1"] == x["eps0_cases"] for x in (sa, sb)),
            dense_updates_equal=(s5["counts"]["B0"]["cell_updates"] == s5["counts"]["B1"]["cell_updates"]
                                 == s5["counts"]["REFINE"]["cell_updates"]),
            holds=all(x["eps0_equal_b1"] == x["eps0_cases"] for x in (sa, sb, sc))
            and s5["counts"]["B0"]["cell_updates"] == s5["counts"]["B1"]["cell_updates"]
            == s5["counts"]["REFINE"]["cell_updates"])
    return dict(
        gate="X06", protocol="experiments/X06_PROTOCOL.md (with Amendment 1)", commit=commit(),
        environment=dict(python=sys.version, platform=platform.platform()),
        hand_checks=[dict(name=n, ok=ok) for n, ok in hand], lemma_checks=lem,
        negative_controls=neg, mutation_power=mut, tier_a=sa, tier_b=sb, tier_c=sc, timing=tim,
        predictions=pred, acceptance=acceptance)


if __name__ == "__main__":
    print(json.dumps(run(skip_timing="--no-timing" in sys.argv), indent=2))
