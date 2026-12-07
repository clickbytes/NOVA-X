"""PCA P04: calibrated selector study. Used by `python -m architect p04`."""
import importlib.util
import json
import os

from . import p03_campaign as p3
from .model import trace as ref_mod
from .optimizer import selector as sel
from .tests import oracle_p03

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE = ref_mod.SAMPLE


def hand_cases(S):
    ok = []
    ok.append(S.features([0, 1, 2, 10, 11], 5) == (S.feat_log8(5, 1), 10))
    ok.append(S.features(list(range(512)), 512)[1] == 72)
    ok.append(S.choose([((3, 4), 256)], (0, 0)) == 256)
    ok.append(S.choose([((0, 0), 4096), ((0, 0), 64)], (0, 0)) == 64)
    ok.append(S.feat_log8(8, 1) == 24 and S.feat_log8(1, 2) == -8)
    ok.append(S.choose([((0, 0), 64), ((10, 10), 4096)], (9, 9)) == 4096)
    ok.append(S.choose([((0, 0), 64), ((0, 10), 4096)], (0, 9)) == 4096)
    return ok


def sample_of(ws):
    return sorted(ws)[:SAMPLE]


def run(S, train, held, d, h):
    cost = lambda ws, G: oracle_p03.oracle(ws, G, d, h)[1]
    ttab = [{G: cost(ws, G) for G in ref_mod.GS} for _, ws in train]
    static = min(ref_mod.GS, key=lambda G: sum(r[G] / min(r.values()) for r in ttab) / len(ttab))
    table = [(S.features(sample_of(ws), len(ws)), min(r, key=r.get)) for (_, ws), r in zip(train, ttab)]
    fams, mism = {}, 0
    for name, ws in held:
        row = {G: cost(ws, G) for G in ref_mod.GS}; best = min(row.values())
        Gs = S.choose(table, S.features(sample_of(ws), len(ws)))
        Ga = p3.adaptive_choice(ws, d, h)
        mism += ref_mod.simulate(ws, Gs, d, h)[1] != row[Gs]
        f = fams.setdefault(name, dict(sel_regret=[], R={R: dict(sel=[], ada=[], sta=[]) for R in p3.RS}, picks=set()))
        f["sel_regret"].append(row[Gs] / best); f["picks"].add(Gs)
        for R in p3.RS:
            ov = 2 * SAMPLE
            f["R"][R]["sel"].append((ov + (ref_mod.RELAYOUT if Gs != static else 0) + R * row[Gs]) / (R * best))
            f["R"][R]["ada"].append((ov + (ref_mod.RELAYOUT if Ga != static else 0) + R * row[Ga]) / (R * best))
            f["R"][R]["sta"].append(row[static] / best)
    out = dict(static_G=static, table=[[list(f), G] for f, G in table], oracle_mismatches=mism, families={})
    g = p3.gmean
    for n, f in sorted(fams.items()):
        out["families"][n] = dict(selector_regret_max=round(max(f["sel_regret"]), 4), picks=sorted(f["picks"]),
                                  total_vs_best={str(R): dict(selector=round(g(f["R"][R]["sel"]), 4), estimator=round(g(f["R"][R]["ada"]), 4), static=round(g(f["R"][R]["sta"]), 4)) for R in p3.RS})
    out["overall"] = {str(R): {k: round(g([x for f in fams.values() for x in f["R"][R][k]]), 4) for k in ("sel", "ada", "sta")} for R in p3.RS}
    out["selector_regret_max_all"] = round(max(x for f in fams.values() for x in f["sel_regret"]), 4)
    return out


MUT = {
    "M1_runs_ignore_gaps": ("if b != a + 1", "if b != a"),
    "M2_log_floor_off": ("bit_length() - 1 if num >= den", "bit_length() if num >= den"),
    "M3_farthest_not_nearest": ("key = (dist, G, i)", "key = (-dist, G, i)"),
    "M4_tie_to_larger_G": ("key = (dist, G, i)", "key = (dist, -G, i)"),
    "M5_ignore_second_feature": ("+ (f[1] - x[1]) ** 2", "+ 0"),
}


def mutation():
    src = open(os.path.join(HERE, "optimizer", "selector.py"), encoding="utf-8").read(); res = {}
    for n, (o, nw) in MUT.items():
        assert src.count(o) == 1, n
        mod = importlib.util.module_from_spec(importlib.util.spec_from_loader("m", loader=None)); exec(compile(src.replace(o, nw), n, "exec"), mod.__dict__)
        res[n] = dict(detected=not all(hand_cases(mod)))
    return res


def run_all():
    train, held = p3.patterns()
    res = {n: run(sel, train, held, d, h) for n, (d, h) in p3.PARAM_SETS.items()}
    mut = mutation(); b = res["d20_h4"]["overall"]; fam = res["d20_h4"]["families"]
    pred = dict(P1_chosen_cost_equals_oracle=all(r["oracle_mismatches"] == 0 for r in res.values()),
                P2_selector_beats_static_R100=b["100"]["sel"] < b["100"]["sta"],
                P3_selector_beats_estimator_R100=b["100"]["sel"] < b["100"]["ada"],
                P4_selector_loses_to_static_R1=b["1"]["sel"] > b["1"]["sta"],
                P5_outside_range_family_regret_ge_1_5=any(fam[n]["selector_regret_max"] >= 1.5 for n in ("rand_5%", "rand_10%", "contig_10%")),
                P6_hand_cases_and_mutants=all(hand_cases(sel)) and all(v["detected"] for v in mut.values()) and len(mut) == 5)
    return dict(protocol="PCA-P04", hand_cases=hand_cases(sel), results=res, mutants=mut, predictions=pred)


if __name__ == "__main__":
    print(json.dumps(run_all(), indent=1))
