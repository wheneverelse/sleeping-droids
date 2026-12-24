import unittest
from gpu_compare import compare


class MatchedTrials(unittest.TestCase):
    def test_match_only_once(self):
        row=dict(draws=2080,passes=800,ns=20000000)
        self.assertEqual(compare([row,row],[dict(row,ns=19000000)]),[-1.0])
        self.assertEqual(compare([row],[dict(row,ns=1000,passes=801),row]),[0.0])

    def test_outside_tolerance(self):
        row=dict(draws=2080,passes=800,ns=20000000)
        with self.assertRaises(ValueError):
            compare([row],[dict(row,draws=2091),dict(row,passes=789)])
