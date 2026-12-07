import unittest

from architect import p04_campaign as P
from architect.optimizer import selector


class P04(unittest.TestCase):
    def test_hand_cases(self):
        self.assertEqual(P.hand_cases(selector), [True] * 7)

    def test_mutants(self):
        self.assertEqual([k for k, v in P.mutation().items() if not v["detected"]], [])


if __name__ == "__main__":
    unittest.main()
