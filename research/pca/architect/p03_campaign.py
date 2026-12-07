"""PCA P03: charged-cost selection regret. Used by tests and `python -m architect p03`."""
import importlib.util
import json
import math
import os

from .model import trace as ref_mod
from .tests import oracle_p03
from .p02_campaign import Rng

SEED = 20261208
HERE = os.path.dirname(os.path.abspath(__file__))
W = ref_mod.WORDS
PARAM_SETS = {"d20_h4": (20, 4), "d5_h1": (5, 1), "d80_h16": (80, 16)}
RS = (1, 10, 100)


def rand_words(rng, k, lo=0, hi=W):
    s = set()
    while len(s) < k:
        s.add(lo + rng.below(hi - lo))
    return s


def clustered(rng, k, L):
    runs = max(1, k // L)
    starts = set()
    while len(starts) < runs:
        starts.add(rng.below(W // L))
    return {s * L + i for s in starts for i in range(L)}


def contiguous(rng, k):
    s = rng.below(W - k)
    return set(range(s, s + k))


def hotspot(rng, k):
    hot = W // 20
    lo = rng.below(W - hot)
    a = rand_words(rng, k * 8 // 10, lo, lo + hot)
    while len(a) < k:
        x = rng.below(W)
        if not lo <= x < lo + hot:
            a.add(x)
    return a


def patterns():
    rng = Rng(SEED)
    train, held = [], []
    k = lambda num, den: W * num // den
    for seed in range(4):
        train.append(("rand_0.1%", rand_words(rng, k(1, 1000))))
        train.append(("rand_1%", rand_words(rng, k(1, 100))))
        train.append(("clust32_1%", clustered(rng, k(1, 100), 32)))
    for seed in range(4):
        held.append(("rand_0.01%", rand_words(rng, k(1, 10000))))
        held.append(("rand_5%", rand_words(rng, k(5, 100))))
        held.append(("rand_10%", rand_words(rng, k(10, 100))))
        for L in (4, 512):
            held.append((f"clust{L}_1%", clustered(rng, k(1, 100), L)))
            held.append((f"clust{L}_5%", clustered(rng, k(5, 100), L)))
        held.append(("contig_1%", contiguous(rng, k(1, 100))))
        held.append(("contig_10%", contiguous(rng, k(10, 100))))
        held.append(("hotspot_1%", hotspot(rng, k(1, 100))))
    return train, held


def hand_cases(sim):
    ok = []
    ok.append(sim({0}, 64, 20, 4) == (1, 31))
    ok.append(sim({b * 8 for b in range(16)}, 64, 20, 4) == (16, 64))
    ok.append(sim(set(range(16)), 64, 20, 4) == (2, 31))
    ok.append(sim({0}, 65536, 20, 4) == (1, 2077))
    return ok


def est_cost(blocks, G, d, h):
    c = d + 2 + 1 + ref_mod.ceil_div(G, 32) + 6
    return max(h * blocks, c * ref_mod.ceil_div(blocks, 16))


def adaptive_choice(words, d, h):
    ws = sorted(words); k = len(ws); sample = ws[:ref_mod.SAMPLE]
    best = None
    for G in ref_mod.GS:
        dist = len({w * 8 // G for w in sample})
        B = dist if k <= ref_mod.SAMPLE else -(-dist * k // ref_mod.SAMPLE)
        B = min(B, W * 8 // G)
        e = est_cost(B, G, d, h)
        if best is None or e < best[0]:
            best = (e, G)
    return best[1]


def gmean(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs))


def evaluate(sim, orc, train, held, d, h):
    table = {}  # pattern index -> {G: cost}
    mism = 0
    for tag, pats in (("t", train), ("h", held)):
        for i, (name, ws) in enumerate(pats):
            row = {}
            for G in ref_mod.GS:
                a = sim(ws, G, ref_mod.__dict__["WORDS"] and d, h) if False else sim(ws, G, d, h)
                b = orc(ws, G, d, h)
                mism += a != b
                row[G] = a[1]
            table[(tag, i)] = row
    # static choice: minimize mean ratio-to-best over training
    def mean_ratio(G):
        return sum(table[("t", i)][G] / min(table[("t", i)].values()) for i in range(len(train))) / len(train)
    static = min(ref_mod.GS, key=mean_ratio)
    fam = {}
    for i, (name, ws) in enumerate(held):
        row = table[("h", i)]; best = min(row.values())
        f = fam.setdefault(name, dict(regret=[], argmin=set(), adaptive={R: [] for R in RS}, static_total={R: [] for R in RS}))
        f["regret"].append(row[static] / best); f["argmin"].add(min(row, key=row.get))
        Gc = adaptive_choice(ws, d, h)
        for R in RS:
            ad = 2 * ref_mod.SAMPLE + (ref_mod.RELAYOUT if Gc != static else 0) + R * row[Gc]
            f["adaptive"][R].append(ad / (R * best)); f["static_total"][R].append(R * row[static] / (R * best))
    out = dict(static_G=static, mismatches=mism, families={})
    for name, f in sorted(fam.items()):
        out["families"][name] = dict(static_regret_gmean=round(gmean(f["regret"]), 4), static_regret_max=round(max(f["regret"]), 4), argmin=sorted(f["argmin"]),
                                     adaptive_vs_best={str(R): round(gmean(f["adaptive"][R]), 4) for R in RS}, static_vs_best={str(R): round(gmean(f["static_total"][R]), 4) for R in RS})
    allreg = [r for f in fam.values() for r in f["regret"]]
    out["static_regret_max_all"] = round(max(allreg), 4); out["static_regret_gmean_all"] = round(gmean(allreg), 4)
    out["adaptive_gmean_all"] = {str(R): round(gmean([x for f in fam.values() for x in f["adaptive"][R]]), 4) for R in RS}
    out["static_gmean_all"] = {str(R): round(gmean([x for f in fam.values() for x in f["static_total"][R]]), 4) for R in RS}
    out["argmin_varies"] = len({g for f in fam.values() for g in f["argmin"]}) > 1
    return out


MUTANTS = {
    "M1_no_host_serialization": ("return len(seen), max(host, max(bank_clock))", "return len(seen), max(bank_clock)"),
    "M2_host_cost_one": ("host += h", "host += 1"),
    "M3_bank_map_mod8": ("queues[j % BANKS].append", "queues[j % 8].append"),
    "M4_no_descriptor_cost": ("ceil_div(DESC, BETA) + ceil_div(G", "0 + ceil_div(G"),
    "M5_no_message_cost": ("ceil_div(G, BETA) + N_MSG", "ceil_div(G, BETA)"),
    "M6_events_per_word": ("        if j in seen:\n            continue\n        seen.add(j)", "        seen.add(j)"),
    "M7_no_queue_cost": ("d + 2 + ceil_div(DESC", "d + ceil_div(DESC"),
    "M8_bank_max_not_sum": ("bank_clock[b] += queues[b].pop(0)", "bank_clock[b] = max(bank_clock[b], queues[b].pop(0))"),
}


def mutation(train, held):
    src = open(os.path.join(HERE, "model", "trace.py"), encoding="utf-8").read(); res = {}
    sample = [p for _, p in (train[:3] + held[:10:3])]
    for name, (old, new) in MUTANTS.items():
        assert src.count(old) == 1, name
        mod = importlib.util.module_from_spec(importlib.util.spec_from_loader("m", loader=None)); exec(compile(src.replace(old, new), name, "exec"), mod.__dict__)
        hand_fail = not all(hand_cases(mod.simulate))
        diff = sum(mod.simulate(ws, G, 20, 4) != oracle_p03.oracle(ws, G, 20, 4) for ws in sample for G in ref_mod.GS)
        res[name] = dict(hand_failed=hand_fail, oracle_disagreements=diff, detected=hand_fail or diff > 0)
    return res


def run_all():
    train, held = patterns()
    hc_ref = hand_cases(ref_mod.simulate); hc_ora = hand_cases(oracle_p03.oracle)
    results = {n: evaluate(ref_mod.simulate, oracle_p03.oracle, train, held, d, h) for n, (d, h) in PARAM_SETS.items()}
    mut = mutation(train, held)
    base = results["d20_h4"]
    pred = dict(
        P1_exact_agreement=all(r["mismatches"] == 0 for r in results.values()),
        P2_static_max_regret_ge_1_25=base["static_regret_max_all"] >= 1.25,
        P3_adaptive_beats_static_at_R100_loses_at_R1=base["adaptive_gmean_all"]["100"] < base["static_gmean_all"]["100"] and base["adaptive_gmean_all"]["1"] > base["static_gmean_all"]["1"],
        P4_P2_survives_all_param_sets=all(r["static_regret_max_all"] >= 1.25 for r in results.values()),
        P5_mutants_8_of_8=all(v["detected"] for v in mut.values()) and len(mut) == 8,
        P6_argmin_varies=base["argmin_varies"])
    return dict(protocol="PCA-P03", seed=SEED, hand_cases=dict(reference=hc_ref, oracle=hc_ora), patterns=dict(train=len(train), held_out=len(held)),
                results=results, mutants=mut, predictions=pred)


if __name__ == "__main__":
    print(json.dumps(run_all(), indent=1))
