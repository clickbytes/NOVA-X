import unittest

from architect import p03_campaign as P
from architect.model import trace
from architect.tests import oracle_p03


class P03(unittest.TestCase):
    def test_hand_cases(self):
        self.assertEqual(P.hand_cases(trace.simulate), [True] * 4)
        self.assertEqual(P.hand_cases(oracle_p03.oracle), [True] * 4)

    def test_agreement_and_mutants(self):
        train, held = P.patterns()
        for ws in [p for _, p in train[:3] + held[:8:2]]:
            for G in trace.GS:
                self.assertEqual(trace.simulate(ws, G, 20, 4), oracle_p03.oracle(ws, G, 20, 4))
        res = P.mutation(train, held)
        self.assertEqual([k for k, v in res.items() if not v["detected"]], [])


if __name__ == "__main__":
    unittest.main()
