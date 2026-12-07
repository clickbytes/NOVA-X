"""X02-opt: matched-validation direct baseline versus layered quotient, persistent minimal machine and cached minimal machine. Protocol: X02_OPT_PROTOCOL.md."""
import json
from itertools import product
from math import ceil
from statistics import median
from time import perf_counter_ns
from x02_quotient import Machine, compile_quotient, direct, execute, ring

SEED = 20261206


class Rng:
    def __init__(self, s): self.s = s
    def next(self):
        self.s = (self.s + 0x9E3779B97F4A7C15) & (2**64 - 1); z = self.s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & (2**64 - 1); z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & (2**64 - 1); return z ^ (z >> 31)
    def below(self, n): return self.next() % n


def direct_checked(m, state, word):
    n = len(m.observation)
    if type(state) is not int or not 0 <= state < n: raise ValueError("state")
    out = [m.observation[state]]
    for a in word:
        row = m.next_state[state]
        if type(a) is not int or not 0 <= a < len(row): raise ValueError("invalid symbol")
        state = row[a]; out.append(m.observation[state])
    return tuple(out)


class Minimal:
    """Moore partition refinement to a fixpoint; one table for every horizon."""
    def __init__(self, m):
        n = len(m.observation); cls = list(m.observation); count = len(set(cls))
        while True:
            ids = {}; new = []
            for s in range(n):
                key = (cls[s], tuple(cls[t] for t in m.next_state[s])); new.append(ids.setdefault(key, len(ids)))
            if len(ids) == count: break
            cls, count = new, len(ids)
        # renumber classes by first representative
        ids = {}; reps = []
        for s in range(n):
            if new[s] not in ids: ids[new[s]] = len(reps); reps.append(s)
        self.mapping = tuple(ids[new[s]] for s in range(n))
        self.obs = tuple(m.observation[s] for s in reps)
        self.trans = tuple(tuple(self.mapping[t] for t in m.next_state[s]) for s in reps)
        self.classes = len(reps)
    def run(self, state, word):
        if type(state) is not int or not 0 <= state < len(self.mapping): raise ValueError("state")
        c = self.mapping[state]; out = [self.obs[c]]
        for a in word:
            row = self.trans[c]
            if type(a) is not int or not 0 <= a < len(row): raise ValueError("invalid symbol")
            c = row[a]; out.append(self.obs[c])
        return tuple(out)


class Cached:
    def __init__(self, mm): self.mm = mm; self.cache = {}; self.hits = 0
    def run(self, state, word):
        if type(state) is not int or not 0 <= state < len(self.mm.mapping): raise ValueError("state")
        key = (self.mm.mapping[state], tuple(word)); r = self.cache.get(key)
        if r is None: r = self.cache[key] = self.mm.run(state, word)
        else:
            self.hits += 1
            for a in word:
                if type(a) is not int or not 0 <= a < len(self.mm.trans[0]): raise ValueError("invalid symbol")
        return r


def correctness():
    cases = 0
    for n in (1, 2, 3):
        for table in product(product(range(n), repeat=2), repeat=n):
            for obs in product((0, 1), repeat=n):
                m = Machine(tuple(table), obs); mm = Minimal(m); cc = Cached(mm)
                for s in range(n):
                    for L in range(4):
                        for w in product((0, 1), repeat=L):
                            exp = direct(m, s, w); assert direct_checked(m, s, w) == exp and mm.run(s, w) == exp and cc.run(s, w) == exp; cases += 1
    rng = Rng(SEED)
    for _ in range(400):
        n = 6; m = Machine(tuple(tuple(rng.below(n) for _ in range(3)) for _ in range(n)), tuple(rng.below(2) for _ in range(n))); mm = Minimal(m); cc = Cached(mm)
        for s in range(n):
            for L in range(6):
                for w in product(range(3), repeat=L):
                    exp = direct(m, s, w); assert mm.run(s, w) == exp and cc.run(s, w) == exp; cases += 1
    bad = 0
    m = ring(8); mm = Minimal(m); cc = Cached(mm); q = compile_quotient(m, 2)
    for fn in (lambda: direct_checked(m, 8, ()), lambda: direct_checked(m, 0, (2,)), lambda: mm.run(-1, ()), lambda: mm.run(0, (2,)), lambda: cc.run(8, ()), lambda: cc.run(0, (5,)), lambda: execute(q, 0, (2,))):
        try: fn()
        except ValueError: bad += 1
        else: raise AssertionError("invalid input accepted")
    return cases, bad


def bench(m, queries):
    t = {k: [] for k in ("setup_q1", "setup_q2", "d0", "d1", "q1", "q2", "q3")}; classes = None
    for _ in range(5):
        s = perf_counter_ns(); q1 = compile_quotient(m, 8); t["setup_q1"].append(perf_counter_ns() - s)
        s = perf_counter_ns(); mm = Minimal(m); t["setup_q2"].append(perf_counter_ns() - s); cc = Cached(mm); classes = mm.classes
        s = perf_counter_ns(); e0 = tuple(direct(m, a, w) for a, w in queries); t["d0"].append(perf_counter_ns() - s)
        s = perf_counter_ns(); e1 = tuple(direct_checked(m, a, w) for a, w in queries); t["d1"].append(perf_counter_ns() - s)
        s = perf_counter_ns(); r1 = tuple(execute(q1, a, w) for a, w in queries); t["q1"].append(perf_counter_ns() - s)
        s = perf_counter_ns(); r2 = tuple(mm.run(a, w) for a, w in queries); t["q2"].append(perf_counter_ns() - s)
        s = perf_counter_ns(); r3 = tuple(cc.run(a, w) for a, w in queries); t["q3"].append(perf_counter_ns() - s)
        assert e0 == e1 == r1 == r2 == r3
    med = {k: median(v) for k, v in t.items()}; n = len(queries)
    def be(setup, run):
        saved = (med["d1"] - med[run]) / n
        return ceil(med[setup] / saved) if saved > 0 else None
    return dict(median_ns=med, minimal_classes=classes, cache_hits_last_rep=cc.hits // 1, ratios_over_d1={k: round(med[k] / med["d1"], 3) for k in ("d0", "q1", "q2", "q3")},
                break_even_queries_vs_d1={"q1": be("setup_q1", "q1"), "q2": be("setup_q2", "q2"), "q3": be("setup_q2", "q3")})


def main():
    cases, bad = correctness(); rng = Rng(SEED ^ 2)
    m = ring(4096); w1 = tuple((i, tuple((i >> b) & 1 for b in range(8))) for i in range(4096))
    w2 = tuple((rng.below(4096), tuple(rng.below(2) for _ in range(8))) for _ in range(4096))
    res = dict(W1_x02_queries=bench(m, w1), W2_random_queries=bench(m, w2), W3_unique_ring_control=bench(ring(4096, unique=True), w1))
    r1, r2, r3 = res["W1_x02_queries"]["ratios_over_d1"], res["W2_random_queries"]["ratios_over_d1"], res["W3_unique_ring_control"]["ratios_over_d1"]
    preds = dict(P1_q2_not_slower_than_d1_on_W1_W2=r1["q2"] <= 1.0 and r2["q2"] <= 1.0, P2_q3_ge_3x_faster_on_W1=r1["q3"] <= 1 / 3,
                 P3_no_gain_over_10pct_on_W3=r3["q2"] >= 0.9 and r3["q3"] >= 0.9, P4_q1_slower_than_d1_on_W1=r1["q1"] > 1.0)
    print(json.dumps(dict(protocol="X02-opt", correctness_cases=cases, invalid_rejected=bad, workloads=res, predictions=preds,
                          limits="Python timing on a shared runner; one machine family; Moore refinement unoptimised; Q3 gain reflects workload redundancy."), indent=1))


if __name__ == "__main__": main()
