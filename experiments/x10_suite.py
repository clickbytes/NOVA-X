"""X10 pilot suite: six expressible categories executed through URF0, checked against independent oracles and a native C baseline.

Frozen by X10_PROTOCOL.md / X10_MANIFEST.json. Usage: python x10_suite.py [path-to-baseline-binary] > result.json
"""
import json, os, subprocess, sys, tempfile, time
from math import exp, isclose
from urf0 import Field, Descriptor, execute
from x04_urf import csr, L, D

SEED = 20261206
MUT = os.environ.get("X10_MUTANT", "")  # test-power switch: deliberately breaks one URF0 path; never set in the recorded run
MAN = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "X10_MANIFEST.json")))


class Rng:
    def __init__(self, s): self.s = s & (2**64 - 1)
    def next(self):
        self.s = (self.s + 0x9E3779B97F4A7C15) & (2**64 - 1); z = self.s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & (2**64 - 1); z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & (2**64 - 1); return z ^ (z >> 31)
    def below(self, n): return self.next() % n
    def unit(self): return (self.next() >> 11) / float(1 << 53)


def run(d, fields): return execute(d, fields)[0]


def to_csr(rows): return [0] + [sum(len(r) for r in rows[:i + 1]) for i in range(len(rows))], [c for r in rows for c in r]


def mk_csr(rows):
    off, cols = to_csr(rows) if len(rows) < 50 else (None, None)
    if off is None:
        off = [0]; cols = []
        for r in rows: cols.extend(r); off.append(len(cols))
    return off, cols


def close(a, b): return len(a) == len(b) and all(isclose(x, y, rel_tol=1e-9, abs_tol=1e-12) for x, y in zip(a, b))


# ---------------- C01 / C03: reachability (CSR, bool or) ----------------
def reach_oracle(rows, start):
    seen = set(i for i, s in enumerate(start) if s); stack = list(seen)
    while stack:
        u = stack.pop()
        for v in rows[u]:
            if v not in seen: seen.add(v); stack.append(v)
    return [i in seen for i in range(len(rows))]


def reach_urf(rows, start):
    n = len(rows); off, cols = mk_csr([r + ([] if MUT == "bfs_noself" else [i]) for i, r in enumerate(rows)])
    dom = ("csr", n, tuple(off), tuple(cols)); d = D(dom, "v", "bool", n, (0, 0, 1), L("v", 0, 1, 0), "or")
    v = {"v": Field("bool", tuple(bool(s) for s in start))}
    for _ in range(n + 2):  # a monotone closure converges within n steps; the bound only matters for broken descriptors
        nv = run(d, v)
        if nv["v"].values == v["v"].values: break
        v = nv
    return list(v["v"].values)


def closure_urf(rows, start, nvars):
    r = reach_urf(rows, start); n = nvars
    f = {"r": Field("bool", tuple(r))}
    dc = D(("dense", (n,)), "c", "bool", n, (0, 1), ("and", L("r", 0, 1), L("r", n, 1)), "or")
    du = D(("dense", (n,)), "u", "bool", n, (0, 1), ("and", ("not", L("r", 0, 1)), ("not", L("r", n, 1))), "or")
    f = run(dc, f); f = run(du, f)
    return r, any(f["c"].values), sum(f["u"].values)


def rand_digraph(rng, n, deg):
    return [sorted(set(rng.below(n) for _ in range(deg))) for _ in range(n)]


def c01_cases():
    rng = Rng(SEED ^ 1); out = []
    for t in range(40):
        n = 2 + rng.below(8); rows = rand_digraph(rng, n, 1 + rng.below(3)); out.append(("small_random_%d" % t, "small", rows, [i == 0 for i in range(n)]))
    for n in (1000, 4000): out.append(("scalable_n%d" % n, "scalable", rand_digraph(rng, n, 4), [i == 0 for i in range(n)]))
    n = 500; out.append(("heldout_path_n500", "heldout", [[i + 1] if i + 1 < n else [] for i in range(n)], [i == 0 for i in range(n)]))
    n = 2000; out.append(("heldout_star_n2000", "heldout", [list(range(1, n))] + [[] for _ in range(n - 1)], [i == 0 for i in range(n)]))
    return out


def c03_cases():
    rng = Rng(SEED ^ 3); out = []

    def inst(nv, edges_per, forced):
        rows = [[] for _ in range(2 * nv)]
        for _ in range(edges_per):
            a, b = rng.below(2 * nv), rng.below(2 * nv); rows[a].append(b)
            rows[(b + nv) % (2 * nv)].append((a + nv) % (2 * nv))  # contrapositive
        rows = [sorted(set(r)) for r in rows]; start = [False] * (2 * nv)
        for _ in range(forced): start[rng.below(2 * nv)] = True
        return rows, start
    for t in range(40):
        nv = 3 + rng.below(6); rows, start = inst(nv, nv, 1 + rng.below(2)); out.append(("small_random_%d" % t, "small", nv, rows, start))
    for nv in (1000, 4000): rows, start = inst(nv, int(1.2 * nv), 3); out.append(("scalable_vars%d" % nv, "scalable", nv, rows, start))
    nv = 400; rows = [[] for _ in range(2 * nv)]
    for i in range(nv - 1): rows[i].append(i + 1); rows[nv + i + 1].append(nv + i)
    start = [False] * (2 * nv); start[0] = True; out.append(("heldout_chain_vars400", "heldout", nv, rows, start))
    nv = 300; rows = [[] for _ in range(2 * nv)]
    for i in range(nv - 1): rows[i].append(i + 1); rows[nv + i + 1].append(nv + i)
    rows[nv - 1].append(nv + 0)  # x_last -> not x_0: forced x_0 leads to conflict
    rows[nv + 0].append(nv + 0)
    start = [False] * (2 * nv); start[0] = True; out.append(("heldout_conflict_cycle_vars300", "heldout", nv, rows, start))
    return out


def closure_oracle(rows, start, nv):
    r = reach_oracle(rows, start)
    return r, any(r[i] and r[nv + i] for i in range(nv)), sum(1 for i in range(nv) if not r[i] and not r[nv + i])


# ---------------- C02: triangle count (dense u32) ----------------
def tri_oracle(A, n):
    return sum(1 for i in range(n) for j in range(i + 1, n) if A[i][j] for k in range(j + 1, n) if A[i][k] and A[j][k])


def tri_urf(A, n):
    flat = tuple(A[i][j] for i in range(n) for j in range(n)); f = {"a": Field("u32", flat)}
    dp = D(("dense", (n, n, n)), "p", "u32", n * n, (0, n, 1, 0), ("add" if MUT == "tri_add" else "mul", L("a", 0, n, 0, 1), L("a", 0, 0, 1, n)))
    f = run(dp, f)
    dt = D(("dense", (n, n)), "t", "u32", 1, (0, 0, 0), ("mul", L("a", 0, n, 1), L("p", 0, n, 1)))
    f = run(dt, f); t6 = f["t"].values[0]
    assert t6 % 6 == 0
    return t6 // 6


def c02_cases():
    rng = Rng(SEED ^ 2); out = []

    def sym(n, p):
        A = [[0] * n for _ in range(n)]
        for i in range(n):
            for j in range(i + 1, n):
                if rng.unit() < p: A[i][j] = A[j][i] = 1
        return A
    for t in range(60):
        n = 1 + rng.below(8); out.append(("small_random_%d" % t, "small", n, sym(n, 0.4)))
    for n in (24, 40): out.append(("scalable_n%d" % n, "scalable", n, sym(n, 0.3)))
    n = 20; out.append(("heldout_complete_k20", "heldout", n, [[0 if i == j else 1 for j in range(n)] for i in range(n)]))
    out.append(("heldout_bipartite_k10_10", "heldout", n, [[1 if (i < 10) != (j < 10) else 0 for j in range(n)] for i in range(n)]))
    return out


# ---------------- C05: spring network (CSR f64) ----------------
K_SPRING, DT = 0.25, 0.1


def spring_oracle(rows, x, v, steps):
    x, v = list(x), list(v)
    for _ in range(steps):
        f = [sum(K_SPRING * (x[j] - x[i]) for j in rows[i]) for i in range(len(x))]
        v = [v[i] + DT * f[i] for i in range(len(x))]; x = [x[i] + DT * v[i] for i in range(len(x))]
    return x


def spring_urf(rows, x, v, steps):
    n = len(x); off, cols = mk_csr(rows); dom = ("csr", n, tuple(off), tuple(cols))
    df = D(dom, "f", "f64", n, (0, 1, 0), ("mul", ("lit", "f64", K_SPRING), ("sub", L("x", 0, 1, 0), L("x", 0, 0, 1)) if MUT == "spring_sign" else ("sub", L("x", 0, 0, 1), L("x", 0, 1, 0))))
    dv = D(("dense", (n,)), "v", "f64", n, (0, 1), ("add", L("v", 0, 1), ("mul", ("lit", "f64", DT), L("f", 0, 1))))
    dx = D(("dense", (n,)), "x", "f64", n, (0, 1), ("add", L("x", 0, 1), ("mul", ("lit", "f64", DT), L("v", 0, 1))))
    f = {"x": Field("f64", tuple(x)), "v": Field("f64", tuple(v))}
    for _ in range(steps):
        f = run(df, f); f = run(dv, f); f = run(dx, f)
    return list(f["x"].values)


def c05_cases():
    rng = Rng(SEED ^ 5); out = []
    out.append(("hand_two_body", "small", [[1], [0]], [0.0, 1.0], [0.0, 0.0], 1))
    for t in range(20):
        n = 2 + rng.below(10); rows = [[] for _ in range(n)]
        for _ in range(n):
            a, b = rng.below(n), rng.below(n)
            if a != b: rows[a].append(b); rows[b].append(a)
        out.append(("small_random_%d" % t, "small", rows, [rng.unit() for _ in range(n)], [0.0] * n, 4))
    n = 16; out.append(("small_chain_n16", "small", [[j for j in (i - 1, i + 1) if 0 <= j < n] for i in range(n)], [float(i % 3) for i in range(n)], [0.0] * n, 10))
    for n in (500, 2000): out.append(("scalable_ring_n%d" % n, "scalable", [[(i - 1) % n, (i + 1) % n] for i in range(n)], [rng.unit() for _ in range(n)], [0.0] * n, 5))
    n = 1000; rows = [[] for _ in range(n)]
    for _ in range(3 * n):
        a, b = rng.below(n), rng.below(n)
        if a != b: rows[a].append(b); rows[b].append(a)
    out.append(("heldout_random_network_n1000", "heldout", [sorted(r) for r in rows], [rng.unit() for _ in range(n)], [0.0] * n, 4))
    return out


# ---------------- C14: sparse apply (CSR f64) ----------------
def sparse_oracle(rows, e, c, x, steps):
    x = list(x)
    for _ in range(steps): x = [e[i] * x[i] + sum(c * x[j] for j in rows[i]) for i in range(len(x))]
    return x


def sparse_urf(rows, e, c, x, steps):
    n = len(x); off, cols = mk_csr(rows); dom = ("csr", n, tuple(off), tuple(cols))
    dd = D(("dense", (n,)), "dg", "f64", n, (0, 1), ("mul", L("e", 0, 1), L("x", 0, 1)))
    do = D(dom, "of", "f64", n, (0, 1, 0), ("mul", ("lit", "f64", c), L("x", 0, 0, 1)))
    da = D(("dense", (n,)), "x", "f64", n, (0, 1), ("add", L("of", 0, 1), L("of", 0, 1)) if MUT == "sparse_diag_dropped" else ("add", L("dg", 0, 1), L("of", 0, 1)))
    f = {"x": Field("f64", tuple(x)), "e": Field("f64", tuple(e))}
    for _ in range(steps):
        f = run(dd, f); f = run(do, f); f = run(da, f)
    return list(f["x"].values)


def c14_cases():
    rng = Rng(SEED ^ 14); out = []

    def rnd(n, deg): return [sorted(set(rng.below(n) for _ in range(deg))) for _ in range(n)]
    for t in range(20):
        n = 2 + rng.below(12); out.append(("small_random_%d" % t, "small", rnd(n, 2), [rng.unit() for _ in range(n)], 0.1, [rng.unit() for _ in range(n)], 6))
    for n, deg in ((2000, 5), (5000, 2)):
        out.append(("scalable_n%d" % n, "scalable", rnd(n, deg), [rng.unit() for _ in range(n)], 0.1, [rng.unit() for _ in range(n)], 10))
    n = 2000; out.append(("heldout_banded_n2000", "heldout", [[j for j in range(max(0, i - 3), min(n, i + 4)) if j != i] for i in range(n)], [rng.unit() for _ in range(n)], 0.05, [rng.unit() for _ in range(n)], 10))
    out.append(("heldout_blockdiag_n2000", "heldout", [[j for j in range(i // 8 * 8, i // 8 * 8 + 8) if j != i] for i in range(n)], [rng.unit() for _ in range(n)], 0.05, [rng.unit() for _ in range(n)], 10))
    return out


# ---------------- C18: FDTD 1D (affine f64) ----------------
CF = 0.5


def fdtd_oracle(E, H, steps):
    E, H = list(E), list(H); N = len(E)
    for _ in range(steps):
        for i in range(N - 1): H[i] = H[i] + CF * (E[i + 1] - E[i])
        for i in range(1, N): E[i] = E[i] + CF * (H[i] - H[i - 1])
    return E


def fdtd_urf(E, H, steps):
    N = len(E)
    dh = D(("affine", N, (2,) if MUT == "fdtd_offset" else (1,)), "dh", "f64", N, (0, 1, 0), ("mul", ("lit", "f64", CF), ("sub", L("e", 0, 0, 1), L("e", 0, 1, 0))))
    de = D(("affine", N, (-1,)), "de", "f64", N, (0, 1, 0), ("mul", ("lit", "f64", CF), ("sub", L("h", 0, 1, 0), L("h", 0, 0, 1))))
    ah = D(("dense", (N,)), "h", "f64", N, (0, 1), ("add", L("h", 0, 1), L("dh", 0, 1)))
    ae = D(("dense", (N,)), "e", "f64", N, (0, 1), ("add", L("e", 0, 1), L("de", 0, 1)))
    f = {"e": Field("f64", tuple(E)), "h": Field("f64", tuple(H))}
    for _ in range(steps):
        f = run(dh, f); f = run(ah, f); f = run(de, f); f = run(ae, f)
    return list(f["e"].values)


def c18_cases():
    out = []

    def pulse(N, c, w): return [exp(-((i - c) / w) ** 2) for i in range(N)]
    N = 16; out.append(("small_n16", "small", pulse(N, 8, 2.0), [0.0] * N, 50))
    for N, s in ((1000, 200), (2000, 100)): out.append(("scalable_n%d" % N, "scalable", pulse(N, N / 2, 20.0), [0.0] * N, s))
    N = 999; out.append(("heldout_n999_offcentre", "heldout", pulse(N, 0.3 * N, 15.0), [0.0] * N, 150))
    return out


# ---------------- native baseline plumbing ----------------
def write_case(kind, body):
    p = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False); p.write(body); p.close(); return p.name


def native(binary, kind, body):
    if not binary: return None, None
    path = write_case(kind, body)
    try:
        out = subprocess.run([binary, path], capture_output=True, text=True, check=True).stdout.split()
    finally: os.unlink(path)
    t = float(out[out.index("TIME_S") + 1]); return out[:out.index("TIME_S")], t


def ints(a): return " ".join(str(int(x)) for x in a)
def flts(a): return " ".join(repr(float(x)) for x in a)


def timed(fn):
    t0 = time.perf_counter(); r = fn(); return r, time.perf_counter() - t0


def evaluate(binary):
    cats = {}

    def record(cid, name, tier, ok, urf_s, nat_s=None, size=None, note=None):
        cats.setdefault(cid, []).append(dict(case=name, tier=tier, passed=bool(ok), urf_seconds=round(urf_s, 6), native_seconds=nat_s, size=size, note=note))

    for name, tier, rows, start in c01_cases():
        want = reach_oracle(rows, start); got, s = timed(lambda: reach_urf(rows, start)); ok = got == want; ns = None
        if tier != "small" and binary:
            off, cols = mk_csr(rows); nout, ns = native(binary, 1, "1\n%d %d\n%s\n%s\n%s\n" % (len(rows), len(cols), ints(off), ints(cols), ints(start)))
            ok = ok and [bool(int(x)) for x in nout] == want
        record("C01", name, tier, ok, s, ns, len(rows))
    for name, tier, nv, rows, start in c03_cases():
        want = closure_oracle(rows, start, nv); (r, cf, un), s = timed(lambda: closure_urf(rows, start, nv)); ok = (r, cf, un) == want; ns = None
        if tier != "small" and binary:
            off, cols = mk_csr(rows); nout, ns = native(binary, 3, "3\n%d %d\n%s\n%s\n%s\n" % (len(rows), len(cols), ints(off), ints(cols), ints(start)))
            ok = ok and [bool(int(x)) for x in nout[:-2]] == want[0] and bool(int(nout[-2])) == want[1] and int(nout[-1]) == want[2]
        record("C03", name, tier, ok, s, ns, 2 * nv)
    for name, tier, n, A in c02_cases():
        want = tri_oracle(A, n); got, s = timed(lambda: tri_urf(A, n)); ok = got == want; ns = None
        if tier != "small" and binary:
            nout, ns = native(binary, 2, "2\n%d\n%s\n" % (n, ints([A[i][j] for i in range(n) for j in range(n)]))); ok = ok and int(nout[0]) == 6 * want
        record("C02", name, tier, ok, s, ns, n)
    for name, tier, rows, x, v, steps in c05_cases():
        want = spring_oracle(rows, x, v, steps); got, s = timed(lambda: spring_urf(rows, x, v, steps)); ok = close(got, want); ns = None
        if name == "hand_two_body": ok = ok and close(got, [0.0025, 0.9975])  # hand value: f=+-0.25, v=+-0.025, x moves by 0.0025
        if tier != "small" and binary:
            off, cols = mk_csr(rows); nout, ns = native(binary, 5, "5\n%d %d %d\n%s\n%s\n%r %r\n%s\n%s\n" % (len(rows), len(cols), steps, ints(off), ints(cols), K_SPRING, DT, flts(x), flts(v)))
            ok = ok and close([float(t) for t in nout], want)
        record("C05", name, tier, ok, s, ns, len(x))
    for name, tier, rows, e, c, x, steps in c14_cases():
        want = sparse_oracle(rows, e, c, x, steps); got, s = timed(lambda: sparse_urf(rows, e, c, x, steps)); ok = close(got, want); ns = None
        if tier != "small" and binary:
            off, cols = mk_csr(rows); nout, ns = native(binary, 14, "14\n%d %d %d\n%s\n%s\n%r\n%s\n%s\n" % (len(rows), len(cols), steps, ints(off), ints(cols), c, flts(e), flts(x)))
            ok = ok and close([float(t) for t in nout], want)
        record("C14", name, tier, ok, s, ns, len(x))
    for name, tier, E, H, steps in c18_cases():
        want = fdtd_oracle(E, H, steps); got, s = timed(lambda: fdtd_urf(E, H, steps)); ok = close(got, want); ns = None
        if tier != "small" and binary:
            nout, ns = native(binary, 18, "18\n%d %d %r\n%s\n%s\n" % (len(E), steps, CF, flts(E), flts(H))); ok = ok and close([float(t) for t in nout], want)
        record("C18", name, tier, ok, s, ns, len(E))
    return cats


def rule_checks():
    ops = set(MAN["urf0_ops"]); res = {}
    for c in MAN["categories"]:
        missing = [o for o in c["required_ops"] if o not in ops]
        if not missing: continue
        probe = Descriptor(("dense", (2,)), "o", "f64", 2, (0, 1), (missing[0], ("lit", "f64", 1.0), ("lit", "f64", 2.0)), "sum")
        try: execute(probe, {}); res[c["id"]] = dict(missing=missing, rejected=False)
        except ValueError as e: res[c["id"]] = dict(missing=missing, rejected=True, reason=str(e))
    return res


def main():
    binary = sys.argv[1] if len(sys.argv) > 1 else None
    cats = evaluate(binary); rc = rule_checks()
    ops = set(MAN["urf0_ops"]); expressible = [c["id"] for c in MAN["categories"] if set(c["required_ops"]) <= ops]
    summary = {}; passed_cats = []; ratios = {}
    for cid in expressible:
        cs = cats[cid]; allp = all(c["passed"] for c in cs); passed_cats.append(cid) if allp else None
        big = max((c for c in cs if c["native_seconds"] is not None), key=lambda c: c["size"], default=None)
        r = None if big is None else big["urf_seconds"] / big["native_seconds"]
        ratios[cid] = r
        summary[cid] = dict(cases=len(cs), failed=[c["case"] for c in cs if not c["passed"]], all_passed=allp, largest_case=big and big["case"],
                            urf_over_native_time=None if r is None else round(r, 1))
    H1 = all(c["passed"] for v in cats.values() for c in v) and all(v["rejected"] for v in rc.values())
    H3n = sum(1 for r in ratios.values() if r is not None and r <= 1.25); H4n = sum(1 for r in ratios.values() if r is not None and r <= 0.5)
    result = dict(protocol="X10", seed=SEED, categories_total=len(MAN["categories"]), expressible=expressible, rule_checks=rc, summary=summary, cases=cats,
                  hypotheses=dict(
                      H1_soundness=dict(all_cases_match_oracle=all(c["passed"] for v in cats.values() for c in v), rule_probes_rejected=sum(v["rejected"] for v in rc.values()), rule_probes_total=len(rc), holds=H1),
                      H2_coverage=dict(covered=len(passed_cats), of=len(MAN["categories"]), target=20, met=len(passed_cats) >= 20),
                      H3_parity=dict(within_1_25x=H3n, of=len(MAN["categories"]), target=20, met=H3n >= 20, note="non-expressible categories count as failed"),
                      H4_specialisation=dict(categories_with_2x_speedup=H4n, target=3, met=H4n >= 3, energy="not measured"),
                      H5_architecture="see rtl X09/X10 cycle results; not computed here"))
    print(json.dumps(result, indent=1))
    return 0 if H1 else 1


if __name__ == "__main__": sys.exit(main())
