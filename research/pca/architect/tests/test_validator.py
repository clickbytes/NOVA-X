"""P00 acceptance: registry completeness, negative and positive controls, runtime requests."""
import copy
import json
import os
import unittest

from architect.schema import validator

ARCH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODES = {"E-SCHEMA", "E-UNKNOWN-KEY", "E-MISSING", "E-TYPE", "E-RANGE", "E-ENUM", "E-POW2", "E-DIVIDES", "E-ALIGN",
         "E-DESCRIPTOR", "E-BLOCK-EXCEEDS-BANK", "E-OVERCOMMIT", "E-TOPOLOGY", "E-DEPENDENCY", "E-IMMUTABLE",
         "E-BOOT-ONLY", "E-CAPABILITY", "E-EPOCH", "E-RESERVATION", "E-REQUEST"}


def load(rel):
    with open(os.path.join(ARCH, rel), encoding="utf-8") as f:
        return json.load(f)


def patched(base, patch):
    m = copy.deepcopy(base)
    for path, value in patch:
        *parents, leaf = path.split(".")
        node = m
        for key in parents:
            node = node.setdefault(key, {})
        if value == "__delete__":
            node.pop(leaf)
        else:
            node[leaf] = value
    return m


class Registry(unittest.TestCase):
    def test_every_parameter_is_fully_specified(self):
        for spec in validator.REGISTRY["parameters"]:
            with self.subTest(spec["path"]):
                for key in ("unit", "type", "class", "configured_at", "required", "depends_on", "description"):
                    self.assertIn(key, spec)
                self.assertIn(spec["class"], ("P", "C", "D"))
                self.assertTrue(spec["description"] and spec["unit"])
                self.assertIn(spec["path"].rsplit(".", 1)[0], validator.SECTIONS)
                for dep in spec["depends_on"]:
                    self.assertIn(dep, validator.PARAMS)
                if spec["type"] in ("int", "int-list"):
                    self.assertTrue("enum" in spec or ("min" in spec and "max" in spec))

    def test_paths_are_unique(self):
        paths = [p["path"] for p in validator.REGISTRY["parameters"]]
        self.assertEqual(len(paths), len(set(paths)))


class Controls(unittest.TestCase):
    def setUp(self):
        self.controls = load("tests/negative_controls.json")
        self.base = load(self.controls["base"])

    def test_base_is_valid(self):
        report = validator.validate(self.base)
        self.assertTrue(report["ok"], report["errors"])
        self.assertEqual(report["warnings"], [])

    def test_negative_controls(self):
        cases = self.controls["cases"]
        self.assertGreaterEqual(len(cases), 20)
        for case in cases:
            with self.subTest(case["name"]):
                self.assertIn(case["expected"], CODES)
                manifest = patched(self.base, case["patch"])
                if "requests" in case:
                    manifest["requests"] = case["requests"]
                    report = validator.validate(manifest)
                    self.assertTrue(report["ok"], report["errors"])
                    self.assertTrue(all(r["ok"] for r in report["requests"][:-1]), report["requests"])
                    self.assertEqual(report["requests"][-1]["code"], case["expected"], report["requests"][-1])
                else:
                    report = validator.validate(manifest)
                    self.assertFalse(report["ok"])
                    self.assertEqual([e["code"] for e in report["errors"]], [case["expected"]], report["errors"])

    def test_positive_profiles(self):
        for name in ("plan-example.json", "pca-draft-0-migrated.json", "plan-example-requests.json"):
            with self.subTest(name):
                report = validator.validate(load("profiles/" + name))
                self.assertTrue(report["ok"], report["errors"])
        migrated = validator.validate(load("profiles/pca-draft-0-migrated.json"))
        self.assertEqual([w["code"] for w in migrated["warnings"]], ["W-UNMODELED"])
        layout = migrated["layout"]
        self.assertEqual(layout["payload_bytes"] + layout["padding_bytes"] + layout["metadata_total_bytes"] + layout["stranded_bytes"],
                         layout["capacity_bytes"])

    def test_literal_plan_translation_is_rejected(self):
        report = validator.validate(load("profiles/plan-example-as-given.json"))
        self.assertFalse(report["ok"])
        self.assertEqual(sorted(e["path"] for e in report["errors"]),
                         ["configurable.memory.descriptor_bits", "physical.fabric.endpoints"])

    def test_legacy_draft_profile_is_rejected(self):
        with open(os.path.join(os.path.dirname(ARCH), "profiles", "example.json"), encoding="utf-8") as f:
            report = validator.validate(json.load(f))
        self.assertEqual([e["code"] for e in report["errors"]], ["E-SCHEMA"])

    def test_request_sequence_and_costs(self):
        report = validator.validate(load("profiles/plan-example-requests.json"))
        got = [(r["ok"], r.get("code")) for r in report["requests"]]
        self.assertEqual(got, [(True, None), (False, "E-CAPABILITY"), (False, "E-IMMUTABLE"), (False, "E-CAPABILITY"),
                               (False, "E-EPOCH"), (True, None), (False, "E-RESERVATION"), (False, "E-BOOT-ONLY")])
        split = report["requests"][5]["cost"]
        old, new = 251658240 // 4096, 251658240 // 2048
        self.assertEqual(split["descriptor_bytes_written"], new * 32)
        self.assertEqual(split["peak_descriptor_bytes"], (old + new) * 32)
        self.assertEqual(split["payload_bytes_moved"], "unmodeled")
        self.assertGreater((251658240 // 2048 + 251658240 // 1024) * 32, 7864320)

    def test_validation_is_pure(self):
        manifest = load("profiles/plan-example-requests.json")
        before = copy.deepcopy(manifest)
        self.assertEqual(validator.validate(manifest), validator.validate(manifest))
        self.assertEqual(manifest, before)


if __name__ == "__main__":
    unittest.main()
