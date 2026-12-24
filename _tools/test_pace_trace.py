import unittest
from pace_trace import clock_offset, unique_matches


class TraceAlignmentTest(unittest.TestCase):
    def test_suspend_or_missing_clock(self):
        for values in ([], [1], [1, 2000000]):
            with self.assertRaises(ValueError):
                clock_offset(values)
        self.assertEqual(clock_offset([1000, 1002, 1010]), 1002)

    def test_ambiguous_or_distant_endpoints_are_not_assigned(self):
        self.assertEqual(unique_matches([10, 20, 30], [8, 12, 21, 33], 2), {20: 2})
        with self.assertRaises(ValueError):
            unique_matches([10, 11], [10], 2)

    def test_deadlines_keep_previous_display_lateness_separate(self):
        from pace_trace import timing_groups
        gaps = [(0, 41000000, 34000000), (41000000, 99000000, 61000000),
                (99000000, 165000000, 120000000), (165000000, 220000000, None)]
        expected = {0:0, 41000000:33000000, 99000000:99000000, 165000000:165000000}
        self.assertEqual(timing_groups(gaps, expected, 33000000), {
            (1, False, "after target"):1, (2, True, "last quarter"):1, (2, True, "earlier"):1})
