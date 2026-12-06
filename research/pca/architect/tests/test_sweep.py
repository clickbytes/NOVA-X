"""P01 acceptance over the full grid: counts, oracle recomputation of every row, fronts, selection, determinism."""
import os
import re
import unittest
from fractions import Fraction

from architect.optimizer import sweep
from architect.tests import oracle

RUN = {}
FROZEN_GRID_SHA = "ea13cf8feececc4e3fa6a35067aae8af71a8a5ce0852138d1d9c6c4261467351"


def setUpModule():
    RUN["summary"], RUN["rows"], RUN["text"] = sweep.run()
    RUN["grid"], _ = sweep.load_grid()


def close(a, b, rel=1e-9):
    if b is None or a is None:
        return a is b
    a, b = float(a), float(b)
    return abs(a - b) <= rel * max(abs(a), abs(b)) + 1e-300


class Grid(unittest.TestCase):
    def test_grid_is_the_frozen_input(self):
        self.assertEqual(RUN["summary"]["grid_sha256"], FROZEN_GRID_SHA)
        with open(os.path.join(sweep.ARCH, "P00_P01_PROTOCOL.md"), encoding="utf-8") as f:
            self.assertIn(FROZEN_GRID_SHA, f.read())

    def test_counts_and_budget(self):
        s = RUN["summary"]
        self.assertEqual(s["rows"], 27000)
        self.assertLessEqual(s["evaluations"], s["search_budget_evaluations"])
        for mode, c in s["counts"].items():
            self.assertEqual(c["combinations"], 13500)
            self.assertEqual(c["accepted"] + c["rejected"], 13500)
        for row in RUN["rows"]:
            self.assertEqual(row["status"] == "rejected", bool(row["codes"]))
            if row["codes"]:
                self.assertTrue(all(re.fullmatch(r"E-[A-Z-]+", c) for c in row["codes"].split(";")))

    def test_internal_checks_and_hand_values(self):
        s = RUN["summary"]
        self.assertEqual(set(s["internal_violations"].values()), {0}, s["internal_violations"])
        self.assertTrue(all(h["ok"] for h in s["hand_values"]), [h for h in s["hand_values"] if not h["ok"]])


class OracleRows(unittest.TestCase):
    def test_every_row_matches_independent_recomputation(self):
        grid = RUN["grid"]
        dc0, dc1 = (sum(grid["descriptor_conventions"][k]["fields_bits"].values()) for k in ("DC-0", "DC-1"))
        checked = 0
        for row in RUN["rows"]:
            block, meta, banks, e = row["logical_block_bytes"], row["metadata_bytes_per_block"], row["banks"], row["engines_per_bank"]
            lay = oracle.layout(row["mode"], row["capacity_bytes"], block, banks, meta)
            if lay is None:
                self.assertEqual(row["codes"], "E-BLOCK-EXCEEDS-BANK")
                continue
            self.assertEqual(row["status"], "accepted")
            for key in ("blocks", "max_blocks_per_bank", "payload_bytes", "physical_bytes", "metadata_total_bytes", "stranded_bytes"):
                self.assertEqual(row[key], lay[key], key)
            self.assertEqual(row["overhead"], float(lay["overhead"]))
            self.assertEqual(Fraction(*row["_overhead_exact"]), lay["overhead"])
            self.assertEqual(row["refs_dc0"], oracle.references(meta, dc0, lay["blocks"]))
            self.assertEqual(row["refs_dc1"], oracle.references(meta, dc1, lay["blocks"]))
            self.assertEqual("W-IDLE-ENGINES" in row["warnings"], e > lay["max_blocks_per_bank"])
            f = Fraction(*map(int, row["activity"].split("/")))
            for name, pattern in grid["patterns"].items():
                expected = oracle.pattern(lay, block, meta, e, banks, pattern["kind"], pattern["element_bytes"], f)
                for key, value in expected.items():
                    self.assertTrue(close(row[name + "_" + key], value), (name, key, row[name + "_" + key], value))
            checked += 1
        self.assertEqual(checked, 27000 - 75)

    def test_rejections_are_exactly_the_bank_overflows(self):
        rejected = {(r["mode"], r["capacity_bytes"], r["logical_block_bytes"], r["banks"]) for r in RUN["rows"] if r["status"] == "rejected"}
        self.assertEqual(rejected, {("equal_physical", 4 << 30, 64 << 20, 64)})


class Fronts(unittest.TestCase):
    def test_fast_front_equals_brute_force(self):
        grid, rows = RUN["grid"], RUN["rows"]
        for (mode, capacity, activity), members in sweep.scenario_groups(rows, grid).items():
            for name in grid["patterns"]:
                points = [sweep.objectives(rows[j], name) for j in members]
                brute = {members[i] for i in oracle.brute_front(points)}
                flagged = {j for j in members if rows[j][name + "_front"] == 1}
                self.assertEqual(flagged, brute, (mode, capacity, activity, name))

    def test_granularity_fronts_equal_brute_force(self):
        grid, rows = RUN["grid"], RUN["rows"]
        recorded = {(g["mode"], g["capacity_bytes"], g["activity"], g["pattern"]): g["front"] for g in RUN["summary"]["granularity_fronts"]}
        for (mode, capacity, activity), members in sweep.scenario_groups(rows, grid).items():
            members = [j for j in members if rows[j]["engines_per_bank"] == 1]
            for name in grid["patterns"]:
                points = [(rows[j]["overhead"], rows[j][name + "_touched_per_changed"], -rows[j]["refs_dc0"]) for j in members]
                grouped = {}
                for i in oracle.brute_front(points):
                    r = rows[members[i]]
                    grouped.setdefault((r["logical_block_bytes"], r["metadata_bytes_per_block"]), []).append(r["banks"])
                self.assertEqual(recorded[(mode, capacity, activity, name)], [[g, m, sorted(b)] for (g, m), b in sorted(grouped.items())])


class Selection(unittest.TestCase):
    def test_selected_candidates_are_feasible_and_unbeaten(self):
        grid, rows = RUN["grid"], RUN["rows"]
        for refs_key, entries in (("refs_dc0", RUN["summary"]["selections"]), ("refs_dc1", RUN["summary"]["selections_dc1_sensitivity"])):
            for entry in entries:
                cands = sweep.candidates(rows, grid, entry["mode"], entry["capacity_bytes"])
                budget = Fraction(entry["overhead_budget"])
                feasible = [c for c in cands if c["overhead"] <= budget and c[refs_key] is not None and c[refs_key] >= entry["min_refs"]]
                self.assertEqual(entry["feasible"], len(feasible))
                if not feasible:
                    self.assertIsNone(entry["selected"])
                    continue
                sel = entry["selected"]
                key = (sel["logical_block_bytes"], sel["metadata_bytes_per_block"], sel["banks"])
                chosen = next(c for c in feasible if c["key"] == key)
                self.assertTrue(all(c["train"] >= chosen["train"] for c in feasible))
                self.assertEqual(entry["regret_product_ratio"], chosen["held"] / min(c["held"] for c in feasible))
                self.assertGreaterEqual(entry["regret_product_ratio"], 1.0)


class Determinism(unittest.TestCase):
    def test_second_run_is_identical(self):
        summary, _, text = sweep.run()
        self.assertEqual(text, RUN["text"])
        self.assertEqual(sweep.deterministic_view(summary), sweep.deterministic_view(RUN["summary"]))


if __name__ == "__main__":
    unittest.main()
