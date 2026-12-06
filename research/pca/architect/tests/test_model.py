"""P01 model checks against hand values and brute-force enumeration on scaled-down machines."""
import unittest
from fractions import Fraction

from architect.model import memory
from architect.schema import validator
from architect.tests import oracle


def manifest(capacity, banks, block, meta, payload=None):
    mem = {"logical_block_bytes": block, "metadata_bytes_per_block": meta, "descriptor_bits": 8}
    if payload is not None:
        mem["payload_bytes"] = payload
    return {"schema": validator.SCHEMA_ID, "name": "t", "configurable": {"memory": mem},
            "physical": {"memory": {"capacity_bytes": capacity, "banks": banks, "engines_per_bank": 1}}}


class Allocation(unittest.TestCase):
    def test_bank_local_placement_matches_byte_level_oracle(self):
        cases = 0
        for banks in (1, 2, 3):
            for block in (64, 128, 256):
                for meta in (1, 7, 8, 32, 100):
                    for bank_bytes in range(1, 1400, 23):
                        report = validator.validate(manifest(bank_bytes * banks, banks, block, meta))
                        count, left = oracle.place(bank_bytes, block, meta)
                        cases += 1
                        if count == 0:
                            self.assertEqual([e["code"] for e in report["errors"]], ["E-BLOCK-EXCEEDS-BANK"])
                            continue
                        lay = report["layout"]
                        self.assertEqual((lay["blocks"], lay["stranded_bytes"]), (banks * count, banks * left))
        self.assertEqual(cases, 3 * 3 * 5 * len(range(1, 1400, 23)))

    def test_payload_fit_matches_oracle(self):
        for banks in (1, 2, 4):
            for block in (64, 128):
                for meta in (1, 8, 33):
                    for payload in range(1, 3000, 97):
                        for bank_bytes in (300, 700, 1500):
                            report = validator.validate(manifest(bank_bytes * banks, banks, block, meta, payload))
                            n = -(-payload // block)
                            fits = -(-n // banks) <= oracle.place(bank_bytes, block, meta)[0]
                            self.assertEqual(report["ok"], fits, (banks, block, meta, payload, bank_bytes))
                            if fits:
                                lay = report["layout"]
                                self.assertEqual(lay["padding_bytes"], n * block - payload)
                                self.assertEqual(memory.equal_payload_capacity(payload, block, banks, meta) <= bank_bytes * banks, True)


class Activity(unittest.TestCase):
    FRACTIONS = (Fraction(0), Fraction(1, 100), Fraction(1, 4), Fraction(1, 3), Fraction(1, 2), Fraction(9, 10), Fraction(1))

    def test_bernoulli_matches_subset_enumeration(self):
        for nblocks, block, element in ((8, 8, 8), (4, 16, 8), (2, 32, 8), (3, 32, 8), (1, 64, 8), (6, 16, 8),
                                        (8, 8, 32), (4, 16, 32), (12, 8, 32), (3, 64, 16)):
            for f in self.FRACTIONS:
                with self.subTest(nblocks=nblocks, block=block, element=element, f=f):
                    exact = oracle.bernoulli_enumerated(nblocks, block, element, f)
                    got = memory.bernoulli_active(nblocks, block, element, f.numerator, f.denominator)
                    self.assertAlmostEqual(got, float(exact), delta=1e-12 * max(1.0, float(exact)))

    def test_contiguous_matches_offset_enumeration(self):
        for nblocks in (1, 2, 3, 5, 8, 13):
            for block in (8, 16, 32, 64, 128):
                for f in self.FRACTIONS + (Fraction(3, 7), Fraction(99, 100)):
                    with self.subTest(nblocks=nblocks, block=block, f=f):
                        expected = oracle.contiguous_enumerated(nblocks, block, 8, f)
                        self.assertEqual(memory.contiguous_run(nblocks, block, 8, f.numerator, f.denominator), expected)
                        self.assertEqual(oracle.contiguous_closed(nblocks, block, 8, f), expected)

    def test_zero_and_full_activity(self):
        for nblocks, block, element in ((1 << 20, 4096, 8), (64, 64 << 20, 8), (1 << 26, 64, 256)):
            self.assertEqual(memory.bernoulli_active(nblocks, block, element, 0, 1), 0.0)
            self.assertEqual(memory.bernoulli_active(nblocks, block, element, 1, 1), float(nblocks))
            self.assertEqual(memory.contiguous_run(nblocks, block, 8, 0, 1), (0, 0, 0))
            self.assertEqual(memory.contiguous_run(nblocks, block, 8, 1, 1)[1:], (nblocks, nblocks))

    def test_ipow_matches_exact_power(self):
        for num, den in ((99, 100), (19, 20), (1, 2), (9, 10)):
            for n in (0, 1, 2, 7, 8, 64, 128):
                exact = Fraction(num, den) ** n
                self.assertAlmostEqual(memory.ipow(num / den, n), float(exact), delta=1e-14 * float(exact) + 1e-300)


class HandValues(unittest.TestCase):
    """Values frozen in P00_P01_PROTOCOL.md before implementation."""

    def ratio(self, block, meta, element, num, den):
        lay = validator.validate(manifest(16 << 30, 4, block, meta, payload=None))["layout"]
        kind = {"kind": "bernoulli", "element_bytes": element}
        return memory.pattern_metrics(lay, 1, kind, num, den)["touched_per_changed"]

    def test_bernoulli_ratios(self):
        for block, meta, element, num, den, expected in ((64, 8, 8, 1, 100, 8.69122187685899), (1024, 8, 8, 1, 100, 72.94026161468913),
                                                          (64, 8, 8, 1, 2, 2.2412109375), (256, 8, 8, 1, 2, 2.062499999519787),
                                                          (1024, 8, 8, 1, 2, 2.015625), (64, 8, 256, 1, 100, 1.125),
                                                          (256, 8, 256, 1, 100, 1.03125), (1024, 8, 256, 1, 100, 3.9711833671875)):
            self.assertAlmostEqual(self.ratio(block, meta, element, num, den), expected, delta=1e-12 * expected)

    def test_references(self):
        self.assertEqual(memory.dependency_refs(32, 56, 4194304), 9)
        self.assertEqual(memory.dependency_refs(8, 56, 64), 1)
        self.assertEqual(memory.dependency_refs(8, 56, 4096), 0)
        self.assertIsNone(memory.dependency_refs(8, 100, 64))
        for n in list(range(1, 300)) + [4095, 4096, 4097, 1 << 22, (1 << 22) + 1]:
            for meta in (8, 32, 128):
                for bits in (56, 100):
                    self.assertEqual(memory.dependency_refs(meta, bits, n), oracle.references(meta, bits, n))


if __name__ == "__main__":
    unittest.main()
