import unittest
from issue_stalls import compare, intervals
from test_route_memory import path


def fixture():
    frames = path('base')[:5]
    for f in frames:
        for r in f:
            r.update(rangeWall=5_000_000, lockWall=1_000_000, watchWall=3_000_000)
    return frames


class IssueStalls(unittest.TestCase):
    def test_boundaries_and_gap(self):
        frames = fixture()
        rows = list(intervals(frames, frames[0][-1]['issue'], frames[2][-1]['issue']))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]['watchWall'], 9)
        self.assertEqual(rows[0]['threadCpu'], 18)
        del frames[2]
        self.assertEqual(len(list(intervals(frames, 0, 10**11))), 2)

    def test_long_and_short(self):
        frames = fixture()
        for r in frames[-1]:
            r['issue'] += 22_000_000
        report = list(compare(list(intervals(frames, 0, 10**11))))
        self.assertIn('over 50 ms n=1', report[2])
        self.assertIn('interval=52.000', report[3])
        del frames[1][0]['watchWall']
        with self.assertRaises(ValueError):
            list(intervals(frames, 0, 10**11))
