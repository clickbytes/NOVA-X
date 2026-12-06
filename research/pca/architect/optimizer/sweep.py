"""P01 sweep: generate grid machines, validate them, compute analytical rows, fronts and selections."""
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from fractions import Fraction

from ..model.memory import bernoulli_active, contiguous_run, dependency_refs, equal_payload_capacity, overhead, pattern_metrics
from ..schema.validator import SCHEMA_ID, validate
from .pareto import nondominated

ARCH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GRID_PATH = os.path.join(ARCH, "experiments", "p01_grid.json")
RESULTS = os.path.join(ARCH, "results")
PER_PATTERN = ("active", "changed_bytes", "touched_per_changed", "critical_lb", "hotspot_ub", "front")
BASE_COLUMNS = ("mode", "capacity_bytes", "logical_block_bytes", "banks", "engines_per_bank", "metadata_bytes_per_block",
                "activity", "status", "codes", "warnings", "blocks", "max_blocks_per_bank", "payload_bytes", "physical_bytes",
                "metadata_total_bytes", "stranded_bytes", "overhead", "engines", "blocks_per_engine", "refs_dc0", "refs_dc1")


def load_grid(path=GRID_PATH):
    with open(path, "rb") as f:
        raw = f.read().replace(b"\r\n", b"\n")
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def descriptor_bits(grid, name):
    return sum(grid["descriptor_conventions"][name]["fields_bits"].values())


def machine(grid, mode, capacity, gl, banks, engines, md):
    """Manifest for one grid point. Equal payload fixes payload; equal physical fixes capacity."""
    mem = {"logical_block_bytes": gl, "metadata_bytes_per_block": md,
           "descriptor_bits": descriptor_bits(grid, "DC-0"), "metadata_placement": grid["metadata_placement"]}
    physical = capacity
    if mode == "equal_payload":
        physical = equal_payload_capacity(capacity, gl, banks, md)
        mem["payload_bytes"] = capacity
    return {"schema": SCHEMA_ID, "name": "P01 %s %d/%d/%d/%d/%d" % (mode, capacity, gl, banks, engines, md),
            "physical": {"memory": {"capacity_bytes": physical, "banks": banks, "engines_per_bank": engines}},
            "configurable": {"memory": mem}}


def columns(grid):
    cols = list(BASE_COLUMNS)
    for name, pattern in grid["patterns"].items():
        cols += ["%s_%s" % (name, key) for key in PER_PATTERN]
        if pattern["kind"] == "contiguous":
            cols.append(name + "_aligned_active")
    return cols


def generate_rows(grid):
    """All grid rows in fixed order. Each machine is validated once; activity is a workload axis."""
    rows, layouts = [], []
    dc1 = descriptor_bits(grid, "DC-1")
    for mode in grid["modes"]:
        for capacity in grid["capacity_bytes"]:
            for gl in grid["logical_block_bytes"]:
                for banks in grid["banks"]:
                    for engines in grid["engines_per_bank"]:
                        for md in grid["metadata_bytes_per_block"]:
                            report = validate(machine(grid, mode, capacity, gl, banks, engines, md))
                            layout = report["layout"]
                            for num, den in grid["activity"]:
                                row = {"mode": mode, "capacity_bytes": capacity, "logical_block_bytes": gl, "banks": banks,
                                       "engines_per_bank": engines, "metadata_bytes_per_block": md, "activity": "%d/%d" % (num, den),
                                       "status": "accepted" if report["ok"] else "rejected",
                                       "codes": ";".join(e["code"] for e in report["errors"]),
                                       "warnings": ";".join(w["code"] for w in report["warnings"])}
                                if layout:
                                    on, od = overhead(mode, layout)
                                    row.update(blocks=layout["blocks"], max_blocks_per_bank=layout["max_blocks_per_bank"],
                                               payload_bytes=layout["payload_bytes"], physical_bytes=layout["capacity_bytes"],
                                               metadata_total_bytes=layout["metadata_total_bytes"], stranded_bytes=layout["stranded_bytes"],
                                               overhead=on / od, engines=banks * engines, blocks_per_engine=layout["blocks"] / (banks * engines),
                                               refs_dc0=dependency_refs(md, descriptor_bits(grid, "DC-0"), layout["blocks"]),
                                               refs_dc1=dependency_refs(md, dc1, layout["blocks"]))
                                    row["_overhead_exact"] = (on, od)
                                    for name, pattern in grid["patterns"].items():
                                        for key, value in pattern_metrics(layout, engines, pattern, num, den).items():
                                            row["%s_%s" % (name, key)] = value
                                rows.append(row)
                                layouts.append(layout)
    return rows, layouts


def objectives(row, pattern):
    """Five minimized objectives: O1 overhead, O2 touched/changed, O3 busiest engine, O4 engines, -O5 references."""
    return (row["overhead"], row[pattern + "_touched_per_changed"], row[pattern + "_critical_lb"], row["engines"], -row["refs_dc0"])


def scenario_groups(rows, grid):
    groups = {}
    for i, row in enumerate(rows):
        if row["status"] == "accepted":
            groups.setdefault((row["mode"], row["capacity_bytes"], row["activity"]), []).append(i)
    return groups


def full_fronts(rows, grid):
    out = []
    for (mode, capacity, activity), members in scenario_groups(rows, grid).items():
        for name in grid["patterns"]:
            front = set(members[i] for i in nondominated([objectives(rows[j], name) for j in members]))
            for j in members:
                rows[j][name + "_front"] = int(j in front)
            out.append({"mode": mode, "capacity_bytes": capacity, "activity": activity, "pattern": name,
                        "candidates": len(members), "nondominated": len(front)})
    return out


def granularity_fronts(rows, grid):
    """F1: (O1, O2, -O5) over (Gl, m, banks); engines do not affect these objectives."""
    out = []
    for (mode, capacity, activity), members in scenario_groups(rows, grid).items():
        members = [j for j in members if rows[j]["engines_per_bank"] == grid["engines_per_bank"][0]]
        for name in grid["patterns"]:
            points = [(rows[j]["overhead"], rows[j][name + "_touched_per_changed"], -rows[j]["refs_dc0"]) for j in members]
            grouped = {}
            for i in nondominated(points):
                r = rows[members[i]]
                grouped.setdefault((r["logical_block_bytes"], r["metadata_bytes_per_block"]), []).append(r["banks"])
            out.append({"mode": mode, "capacity_bytes": capacity, "activity": activity, "pattern": name,
                        "candidates": len(members), "front": [[gl, md, sorted(b)] for (gl, md), b in sorted(grouped.items())]})
    return out


def candidates(rows, grid, mode, capacity):
    """Selection candidates (Gl, m, banks) with exact overhead and score products in fixed order."""
    train, held = grid["selection"]["training_patterns"], grid["selection"]["held_out_patterns"]
    out = {}
    for row in rows:
        if (row["mode"], row["capacity_bytes"], row["engines_per_bank"], row["status"]) != (mode, capacity, grid["engines_per_bank"][0], "accepted"):
            continue
        key = (row["logical_block_bytes"], row["metadata_bytes_per_block"], row["banks"])
        c = out.setdefault(key, {"key": key, "overhead": Fraction(*row["_overhead_exact"]), "refs_dc0": row["refs_dc0"],
                                 "refs_dc1": row["refs_dc1"], "train": 1.0, "held": 1.0, "train_n": 0, "held_n": 0})
        for name in train:
            c["train"] *= row[name + "_touched_per_changed"]
            c["train_n"] += 1
        for name in held:
            c["held"] *= row[name + "_touched_per_changed"]
            c["held_n"] += 1
    return list(out.values())


def select(cands, budget, min_refs, refs_key):
    feasible = [c for c in cands if c["overhead"] <= budget and c[refs_key] is not None and c[refs_key] >= min_refs]
    if not feasible:
        return None, feasible
    chosen = min(feasible, key=lambda c: (c["train"], c["overhead"], -c[refs_key]) + c["key"])
    return chosen, feasible


def selections(rows, grid, refs_key):
    out = []
    for mode in grid["modes"]:
        for capacity in grid["capacity_bytes"]:
            cands = candidates(rows, grid, mode, capacity)
            for bn, bd in grid["selection"]["overhead_budgets"]:
                for min_refs in grid["selection"]["min_dependency_refs"]:
                    chosen, feasible = select(cands, Fraction(bn, bd), min_refs, refs_key)
                    entry = {"mode": mode, "capacity_bytes": capacity, "overhead_budget": "%d/%d" % (bn, bd),
                             "min_refs": min_refs, "descriptor": refs_key[-3:].upper().replace("DC", "DC-"),
                             "feasible": len(feasible), "selected": None}
                    if chosen:
                        best = min(feasible, key=lambda c: (c["held"],) + c["key"])
                        gl, md, banks = chosen["key"]
                        entry["selected"] = {"logical_block_bytes": gl, "metadata_bytes_per_block": md, "banks": banks,
                                             "overhead": float(chosen["overhead"]), "refs": chosen[refs_key],
                                             "train_product": chosen["train"], "held_out_product": chosen["held"],
                                             "train_geomean": chosen["train"] ** (1.0 / chosen["train_n"]),
                                             "held_out_geomean": chosen["held"] ** (1.0 / chosen["held_n"])}
                        entry["held_out_best"] = {"logical_block_bytes": best["key"][0], "metadata_bytes_per_block": best["key"][1],
                                                  "banks": best["key"][2], "held_out_product": best["held"]}
                        entry["regret_product_ratio"] = chosen["held"] / best["held"]
                        entry["regret_geomean"] = entry["regret_product_ratio"] ** (1.0 / chosen["held_n"])
                    out.append(entry)
    return out


def engine_fronts(rows, grid, chosen):
    """F2: busiest-engine bytes (O3) vs engines (O4) over (banks, E) for each selected (Gl, m)."""
    targets = sorted({(s["mode"], s["capacity_bytes"], s["selected"]["logical_block_bytes"], s["selected"]["metadata_bytes_per_block"])
                      for s in chosen if s["selected"]})
    out = []
    for mode, capacity, gl, md in targets:
        for num, den in grid["activity"]:
            activity = "%d/%d" % (num, den)
            members = [r for r in rows if r["status"] == "accepted" and (r["mode"], r["capacity_bytes"], r["logical_block_bytes"],
                                                                          r["metadata_bytes_per_block"], r["activity"]) == (mode, capacity, gl, md, activity)]
            for name in grid["selection"]["training_patterns"]:
                points = [(r[name + "_critical_lb"], r["engines"]) for r in members]
                front = nondominated(points)
                out.append({"mode": mode, "capacity_bytes": capacity, "logical_block_bytes": gl, "metadata_bytes_per_block": md,
                            "activity": activity, "pattern": name, "candidates": len(points), "nondominated": len(front),
                            "engine_totals": len({p[1] for p in points}), "engine_totals_on_front": len({points[i][1] for i in front}),
                            "max_engines_on_front": max(points[i][1] for i in front)})
    return out


def internal_checks(rows, layouts, grid):
    """Conservation, controls and monotonicity over every accepted row (exact integers where possible)."""
    v = {"conservation": 0, "zero_activity": 0, "full_activity": 0, "amplification_below_one": 0,
         "overhead_not_monotone_in_metadata": 0, "overhead_not_monotone_in_block_equal_payload": 0}
    seen = set()
    for row, layout in zip(rows, layouts):
        if not layout:
            continue
        lay = layout
        if lay["payload_bytes"] + lay["padding_bytes"] + lay["metadata_total_bytes"] + lay["stranded_bytes"] != lay["capacity_bytes"] or lay["stranded_bytes"] < 0:
            v["conservation"] += 1
        key = id(layout)
        if key not in seen:
            seen.add(key)
            for pattern in grid["patterns"].values():
                if pattern["kind"] == "bernoulli":
                    zero = bernoulli_active(lay["blocks"], lay["logical_block_bytes"], pattern["element_bytes"], 0, 1)
                else:
                    zero = contiguous_run(lay["blocks"], lay["logical_block_bytes"], pattern["element_bytes"], 0, 1)[2]
                v["zero_activity"] += zero != 0
        for name in grid["patterns"]:
            if row["activity"] == "100/100" and row[name + "_active"] != lay["blocks"]:
                v["full_activity"] += 1
            if row[name + "_touched_per_changed"] < 1 - 1e-12:
                v["amplification_below_one"] += 1
    for mode in grid["modes"]:
        series_m, series_g = {}, {}
        for row in rows:
            if row["mode"] != mode or row["status"] != "accepted" or row["activity"] != "100/100":
                continue
            exact = Fraction(*row["_overhead_exact"])
            series_m.setdefault((row["capacity_bytes"], row["logical_block_bytes"], row["banks"], row["engines_per_bank"]), []).append((row["metadata_bytes_per_block"], exact))
            series_g.setdefault((row["capacity_bytes"], row["metadata_bytes_per_block"], row["banks"], row["engines_per_bank"]), []).append((row["logical_block_bytes"], exact))
        for series in series_m.values():
            values = [x for _, x in sorted(series)]
            v["overhead_not_monotone_in_metadata"] += sum(a > b for a, b in zip(values, values[1:]))
        if mode == "equal_payload":
            for series in series_g.values():
                values = [x for _, x in sorted(series)]
                v["overhead_not_monotone_in_block_equal_payload"] += sum(a < b for a, b in zip(values, values[1:]))
    return v


HAND = [
    # (label, mode, capacity, Gl, banks, m, {field: expected}) — values frozen in P00_P01_PROTOCOL.md
    ("equal payload 16 GiB 4 KiB 32 B", "equal_payload", 16 << 30, 4096, 4, 32,
     {"blocks": 4194304, "metadata_total_bytes": 134217728, "overhead": Fraction(1, 128)}),
    ("equal physical 4 GiB 4 banks 64 B 128 B", "equal_physical", 4 << 30, 64, 4, 128,
     {"blocks": 22369620, "payload_bytes": 1431655680, "metadata_total_bytes": 2863311360, "stranded_bytes": 256}),
    ("equal physical 4 GiB 64 banks 64 B 128 B", "equal_physical", 4 << 30, 64, 64, 128,
     {"blocks": 22369600, "payload_bytes": 1431654400, "stranded_bytes": 4096}),
    ("equal physical 16 GiB 64 banks 64 MiB 8 B", "equal_physical", 16 << 30, 64 << 20, 64, 8,
     {"max_blocks_per_bank": 3, "blocks": 192, "stranded_bytes": 4294965760, "overhead": Fraction(1, 4)}),
    ("equal physical 4 GiB 32 banks 64 MiB 8 B", "equal_physical", 4 << 30, 64 << 20, 32, 8,
     {"max_blocks_per_bank": 1, "overhead": Fraction(1, 2)}),
]
HAND_RATIOS = [
    # (label, pattern, Gl, m, activity, expected touched/changed)
    ("random 1% 64 B/8 B", "random", 64, 8, (1, 100), 8.69122187685899),
    ("random 1% 1 KiB/8 B", "random", 1024, 8, (1, 100), 72.94026161468913),
    ("random 50% 64 B/8 B", "random", 64, 8, (1, 2), 2.2412109375),
    ("random 50% 256 B/8 B", "random", 256, 8, (1, 2), 2.062499999519787),
    ("random 50% 1 KiB/8 B", "random", 1024, 8, (1, 2), 2.015625),
    ("clustered 1% 64 B/8 B", "clustered", 64, 8, (1, 100), 1.125),
    ("clustered 1% 256 B/8 B", "clustered", 256, 8, (1, 100), 1.03125),
    ("clustered 1% 1 KiB/8 B", "clustered", 1024, 8, (1, 100), 3.9711833671875),
]


def hand_values(grid):
    out = []

    def layout_of(mode, capacity, gl, banks, md):
        return validate(machine(grid, mode, capacity, gl, banks, 1, md))["layout"]

    for label, mode, capacity, gl, banks, md, expected in HAND:
        lay = layout_of(mode, capacity, gl, banks, md)
        got = dict(lay)
        got["overhead"] = Fraction(*overhead(mode, lay))
        out.append({"case": label, "ok": all(got[k] == v for k, v in expected.items()),
                    "expected": {k: str(v) for k, v in expected.items()}, "got": {k: str(got[k]) for k in expected}})
    lay16 = layout_of("equal_payload", 16 << 30, 4096, 4, 32)
    for label, name, gl, md, (num, den), expected in HAND_RATIOS:
        lay = layout_of("equal_payload", 16 << 30, gl, 4, md)
        got = pattern_metrics(lay, 1, grid["patterns"][name], num, den)["touched_per_changed"]
        out.append({"case": label, "ok": abs(got - expected) <= 1e-12 * expected, "expected": repr(expected), "got": repr(got)})
    lay4 = layout_of("equal_payload", 4 << 30, 64 << 20, 4, 8)
    m = pattern_metrics(lay4, 1, grid["patterns"]["contiguous"], 1, 100)
    run = contiguous_run(lay4["blocks"], lay4["logical_block_bytes"], 8, 1, 100)
    exp_ratio = float(Fraction(2 * ((64 << 20) + 8), 42949680))
    out.append({"case": "contiguous 1% 4 GiB 64 MiB/8 B", "ok": run == (42949680, 1, 2) and m["touched_per_changed"] == exp_ratio,
                "expected": "run 42949680, aligned 1, worst 2, ratio %r" % exp_ratio, "got": "run %d, aligned %d, worst %d, ratio %r" % (run + (m["touched_per_changed"],))})
    lay_b = layout_of("equal_payload", 4 << 30, 64 << 20, 4, 8)
    lay_c = layout_of("equal_payload", 4 << 30, 1 << 20, 4, 8)
    refs = (dependency_refs(32, 56, lay16["blocks"]), dependency_refs(8, 56, lay_b["blocks"]), dependency_refs(8, 56, lay_c["blocks"]))
    out.append({"case": "DC-0 references 16GiB/4KiB/32B, 4GiB/64MiB/8B, 4GiB/1MiB/8B", "ok": refs == (9, 1, 0), "expected": "(9, 1, 0)", "got": str(refs)})
    return out


def format_value(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return repr(value)
    return str(value)


def rows_csv(rows, grid):
    cols = columns(grid)
    lines = [",".join(cols)]
    for row in rows:
        lines.append(",".join(format_value(row.get(c)) for c in cols))
    return "\n".join(lines) + "\n"


def _git(*args):
    try:
        done = subprocess.run(("git", "-c", "safe.directory=*") + args, cwd=ARCH, capture_output=True, text=True, timeout=20)
        return done.stdout.strip() if done.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def counts(rows, grid):
    out = {}
    for mode in grid["modes"]:
        mode_rows = [r for r in rows if r["mode"] == mode]
        rejected, warned = {}, {}
        for r in mode_rows:
            for code in filter(None, r["codes"].split(";")):
                rejected[code] = rejected.get(code, 0) + 1
            for code in filter(None, r["warnings"].split(";")):
                warned[code] = warned.get(code, 0) + 1
        out[mode] = {"combinations": len(mode_rows), "accepted": sum(r["status"] == "accepted" for r in mode_rows),
                     "rejected": sum(r["status"] == "rejected" for r in mode_rows), "rejected_by_code": rejected, "warnings_by_code": warned,
                     "rejected_machines": sorted({(r["capacity_bytes"], r["logical_block_bytes"], r["banks"]) for r in mode_rows if r["status"] == "rejected"})}
    return out


def run(grid_path=GRID_PATH):
    """Run P01. Returns (summary, rows, csv_text)."""
    started = time.perf_counter_ns()
    grid, grid_sha = load_grid(grid_path)
    rows, layouts = generate_rows(grid)
    t_rows = time.perf_counter_ns()
    if len(rows) > grid["search_budget_evaluations"]:
        raise RuntimeError("grid exceeds declared search budget")
    fronts = full_fronts(rows, grid)
    f1 = granularity_fronts(rows, grid)
    t_fronts = time.perf_counter_ns()
    chosen = selections(rows, grid, "refs_dc0")
    sensitivity = selections(rows, grid, "refs_dc1")
    f2 = engine_fronts(rows, grid, chosen)
    t_select = time.perf_counter_ns()
    text = rows_csv(rows, grid)
    status = _git("status", "--porcelain", "--untracked-files=all", "--", ".")
    summary = {
        "protocol": "PCA P00/P01 (architect/P00_P01_PROTOCOL.md)", "iteration": "PCA:I-0001",
        "grid_id": grid["id"], "grid_sha256": grid_sha, "rows": len(rows), "evaluations": len(rows),
        "search_budget_evaluations": grid["search_budget_evaluations"],
        "rows_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "counts": counts(rows, grid), "internal_violations": internal_checks(rows, layouts, grid),
        "hand_values": hand_values(grid), "fronts": fronts, "granularity_fronts": f1,
        "selections": chosen, "selections_dc1_sensitivity": sensitivity, "engine_fronts": f2,
        "run": {"command": "python -m architect " + " ".join(sys.argv[1:]), "commit": _git("rev-parse", "HEAD"),
                "uncommitted_architect_files": [line for line in (status or "").splitlines() if "/results/" not in line],
                "python": sys.version.split()[0], "implementation": platform.python_implementation(), "platform": platform.platform(),
                "elapsed_ns": {"rows_and_validation": t_rows - started, "fronts": t_fronts - t_rows,
                               "selection": t_select - t_fronts, "total": time.perf_counter_ns() - started}},
    }
    return summary, rows, text


def deterministic_view(summary):
    """Summary without run metadata and display-only values computed with libm pow."""
    def strip(node):
        if isinstance(node, dict):
            return {k: strip(v) for k, v in node.items() if k != "run" and not k.endswith("_geomean")}
        if isinstance(node, list):
            return [strip(v) for v in node]
        return node
    return json.loads(json.dumps(strip(summary)))
