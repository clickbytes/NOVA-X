"""PCA P02 acceptance as unit tests (reference vs independent oracle). See architect/P02_PROTOCOL.md."""
import unittest

from architect import p02_campaign as P
from architect.simulator import microcode as ref
from architect.tests import oracle_p02 as ora


class P02(unittest.TestCase):
    def test_hand_scenarios_reference(self):
        failed = [n for n, ok in P.scenarios(ref, ref.Machine, ref.LoadError) if not ok]
        self.assertEqual(failed, [])

    def test_hand_scenarios_oracle(self):
        failed = [n for n, ok in P.scenarios(ora, ora.OracleMachine, ora.LoadError) if not ok]
        self.assertEqual(failed, [])

    def test_differential_campaign(self):
        st = P.campaign(ref.Machine, ora.OracleMachine, 1000)
        self.assertEqual(st["divergences"], 0, st["first_divergence"])
        self.assertTrue({"E-BUDGET", "E-LINK", "E-PERM", "E-RANGE"} <= {k.split(":")[1] for k in st["outcomes"] if k.startswith("ABORT")})

    def test_determinism(self):
        self.assertEqual(P.determinism(ref.Machine, 200), 0)

    def test_every_mutant_detected(self):
        res = P.mutation(100)
        self.assertEqual(len(res), 8)
        self.assertEqual([k for k, v in res.items() if not v["detected"]], [])


if __name__ == "__main__":
    unittest.main()
