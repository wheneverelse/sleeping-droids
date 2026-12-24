import unittest
from pace_windows import summarize


class PacingTest(unittest.TestCase):
    def test_only_count_extra_cycles(self):
        tick = 8333333
        gaps = [(0,4*tick,None), (4*tick,9*tick,7*tick),
                (9*tick,17*tick,12*tick+1), (17*tick,23*tick,None)]
        self.assertEqual(summarize(gaps,tick), ({4:1,5:1,6:1,8:1}, (1,1,1)))

    def test_reject_ambiguous_budget(self):
        with self.assertRaises(ValueError):
            summarize([(0,33333333,None)], 10000000, 30)
        with self.assertRaises(ValueError):
            summarize([(0,33333333,40000000)], 8333333)
        with self.assertRaises(ValueError):
            summarize([], 8333333)
