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

    def test_bracket_uses_elapsed_time_and_never_reuses(self):
        from gpu_compare import bracket
        row = dict(draws=2080, passes=800, ns=20000000, issue=20)
        early = dict(row, ns=18000000, issue=10)
        late = dict(row, ns=21000000, issue=40)
        self.assertEqual(bracket([early], [row, row], [late]), [-1.0])
        with self.assertRaises(ValueError):
            bracket([late], [row], [early])
        with self.assertRaises(ValueError):
            bracket([dict(early, passes=794)], [row], [dict(late, passes=805)])

    def test_bracket_prefers_similar_work_regardless_of_speed(self):
        from gpu_compare import bracket
        row = dict(draws=2080, passes=800, ns=20000000, issue=20)
        early = dict(row, issue=10)
        late = dict(row, issue=30)
        slower = dict(early, ns=22000000)
        self.assertEqual(bracket([dict(early, passes=801), slower], [row], [late]), [1.0])

    def test_motion_requires_similar_input_position(self):
        row = dict(draws=2080, passes=800, ns=20000000, offset=500000000)
        with self.assertRaises(ValueError):
            compare([row], [dict(row, offset=600000001)], max_offset_ns=100000000)
        self.assertEqual(compare([row], [dict(row, offset=400000000)], max_offset_ns=100000000), [0])
