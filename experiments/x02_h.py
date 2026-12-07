"""X02-H: Hopcroft partition refinement versus the X02-opt Moore minimizer. Protocol: X02_H_PROTOCOL.md."""
import importlib.util
import json
import os
from itertools import product
from statistics import median
from time import perf_counter_ns

from x02_opt import Minimal, Rng, SEED
from x02_quotient import Machine, ring

HERE = os.path.dirname(os.path.abspath(__file__))


def hopcroft(next_state, observation):
    n = len(observation); k = len(next_state[0])
    inv = [[[] for _ in range(n)] for _ in range(k)]
    for s in range(n):
        for a in range(k):
            inv[a][next_state[s][a]].append(s)
    by_obs = {}
    for s in range(n): by_obs.setdefault(observation[s], set()).add(s)
    blocks = list(by_obs.values()); where = {}
    for i, b in enumerate(blocks):
        for s in b: where[s] = i
    biggest = max(range(len(blocks)), key=lambda i: len(blocks[i]))
    work = [i for i in range(len(blocks)) if i != biggest]; inwork = set(work)
    while work:
        A = work.pop(); inwork.discard(A); splitter = set(blocks[A])
        for a in range(k):
            X = set()
            for t in splitter: X.update(inv[a][t])
            touched = {}
            for s in X: touched.setdefault(where[s], set()).add(s)
            for y, inter in touched.items():
                rest = blocks[y] - inter
                if not rest: continue
                blocks[y] = inter; blocks.append(rest); new = len(blocks) - 1
                for s in rest: where[s] = new
                if y in inwork: work.append(new); inwork.add(new)
                else:
                    small = y if len(inter) <= len(rest) else new
                    work.append(small); inwork.add(small)
    return frozenset(frozenset(b) for b in blocks)


def moore_partition(m):
    mm = Minimal(m); groups = {}
    for s, c in enumerate(mm.mapping): groups.setdefault(c, set()).add(s)
    return frozenset(frozenset(g) for g in groups.values())


def moore_rounds(m):
    n = len(m.observation); cls = list(m.observation); count = len(set(cls)); r = 0
    while True:
        ids = {}; new = []
        for s in range(n):
            key = (cls[s], tuple(cls[t] for t in m.next_state[s])); new.append(ids.setdefault(key, len(ids)))
        r += 1
        if len(ids) == count: return r
        cls, count = new, len(ids)


def oracle_partition(m):
    n = len(m.observation); k = len(m.next_state[0])
    def sig(s):
        out = []
        for L in range(n):
            for w in product(range(k), repeat=L):
                t = s; tr = [m.observation[t]]
                for a in w: t = m.next_state[t][a]; tr.append(m.observation[t])
                out.append(tuple(tr))
        return tuple(out)
    groups = {}
    for s in range(n): groups.setdefault(sig(s), set()).add(s)
    return frozenset(frozenset(g) for g in groups.values())


def random_machine(rng, n, k, obs):
    return Machine(tuple(tuple(rng.below(n) for _ in range(k)) for _ in range(n)), tuple(rng.below(obs) for _ in range(n)))


def correctness(H=hopcroft, with_moore=True):
    rng = Rng(SEED ^ 5); cases = bad = 0
    def check(m, brute):
        nonlocal cases, bad
        cases += 1; h = H(m.next_state, m.observation)
        ok = (not brute or h == oracle_partition(m)) and (not with_moore or h == moore_partition(m))
        bad += not ok
    for n in (1, 2, 3):
        for rows in product(product(range(n), repeat=2), repeat=n):
            for obs in product(range(2), repeat=n): check(Machine(tuple(rows), tuple(obs)), True)
    for _ in range(3000): check(random_machine(rng, 4 + rng.below(2), 2, 2), True)
    for _ in range(400): check(random_machine(rng, 6 + rng.below(35), 2 + rng.below(3), 2 + rng.below(2)), False)
    return cases, bad


MUT = {
    "M1_no_initial_observation_split": ("by_obs.setdefault(observation[s], set()).add(s)", "by_obs.setdefault(0, set()).add(s)"),
    "M2_drop_last_symbol": ("        for a in range(k):\n            X = set()", "        for a in range(k - 1):\n            X = set()"),
    "M3_new_part_not_queued_when_parent_queued": ("if y in inwork: work.append(new); inwork.add(new)", "if y in inwork: pass"),
    "M4_smaller_not_queued": ("                    work.append(small); inwork.add(small)", "                    pass"),
    "M5_split_needs_two_rest": ("if not rest: continue", "if len(rest) < 2: continue"),
}


def mutation():
    full = open(os.path.join(HERE, "x02_h.py"), encoding="utf-8").read(); res = {}
    a = full.index("def hopcroft"); b = full.index("def moore_partition"); src = full[a:b]
    for name, (o, nw) in MUT.items():
        assert src.count(o) == 1, name
        mod = importlib.util.module_from_spec(importlib.util.spec_from_loader("mut", loader=None))
        exec(compile(src.replace(o, nw), name, "exec"), mod.__dict__)
        cases, bad = correctness(mod.hopcroft, with_moore=False); res[name] = dict(cases=cases, failures=bad, detected=bad > 0)
    return res


def chain(n):
    return Machine(tuple((min(i + 1, n - 1),) * 2 for i in range(n)), tuple(1 if i == n - 1 else 0 for i in range(n)))


def timeit(f, reps=5):
    ts = []
    for _ in range(reps):
        t = perf_counter_ns(); r = f(); ts.append(perf_counter_ns() - t)
    return median(ts) / 1e6, r


def workloads():
    rng = Rng(SEED ^ 6)
    ms = dict(S1_redundant_ring_4096=ring(4096), S2_unique_ring_4096=ring(4096, unique=True), S3_chain_2048=chain(2048), S4_random_4096=random_machine(rng, 4096, 4, 2))
    out = {}
    for name, m in ms.items():
        tm, pm = timeit(lambda: moore_partition(m)); th, ph = timeit(lambda: hopcroft(m.next_state, m.observation))
        out[name] = dict(states=len(m.observation), classes=len(ph), same_partition=pm == ph, moore_rounds=moore_rounds(m), moore_ms=round(tm, 2), hopcroft_ms=round(th, 2), hopcroft_over_moore=round(th / tm, 3))
    return out


def main():
    cases, bad = correctness(); mut = mutation(); wl = workloads()
    s1, s2, s3, s4 = (wl[k] for k in ("S1_redundant_ring_4096", "S2_unique_ring_4096", "S3_chain_2048", "S4_random_4096"))
    preds = dict(P1_equal_to_oracle_and_moore=bad == 0 and all(v["same_partition"] for v in wl.values()),
                 P2_ring_setup_within_3x=all(1 / 3 <= v["hopcroft_over_moore"] <= 3 for v in (s1, s2)),
                 P3_chain_moore_ge_1000_rounds_and_hopcroft_5x_faster=s3["moore_rounds"] >= 1000 and s3["hopcroft_over_moore"] <= 0.2,
                 P4_random_ratio_0_2_to_5=0.2 <= s4["hopcroft_over_moore"] <= 5,
                 P5_mutants_5_of_5=all(v["detected"] for v in mut.values()) and len(mut) == 5)
    print(json.dumps(dict(protocol="X02-H", correctness_cases=cases, correctness_failures=bad, workloads=wl, mutants=mut, predictions=preds,
                          limits="Python timing on a shared runner; hand-written Hopcroft; M timing includes table build while H timing is partition only; setup only; no Paige-Tarjan."), indent=1))


if __name__ == "__main__": main()
