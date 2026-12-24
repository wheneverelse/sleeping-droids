import unittest
from opening_retry import check


class Retry(unittest.TestCase):
    def test_schedule_and_counts(self):
        for frame, expected in enumerate((0, 1, 1, 0)*3):
            row = dict(frame=frame, retryMode=expected, probed=40*expected,
                       busy=10*expected, blocked=6*expected)
            self.assertEqual(check(row),expected)
            for bad in (dict(retryMode=1-expected),dict(blocked=11),dict(busy=41),dict(blocked=-1)):
                with self.assertRaises(ValueError):
                    check(dict(row, **bad))

    def test_long_blocks(self):
        from opening_retry import blocks
        frames = []
        for n in range(321):
            active = int(n//20%2 == 1 and n>0)
            frames.append([dict(serial=n, frame=n, draws=3400, retryMode=active, retryPlan=2,
                                probed=active, busy=0, blocked=0, issue=2_000_000_000+n*50_000_000,
                                issueCpu=n*1000, ns=100, lockWall=10, rangeWall=20)])
        gaps = [(0,2_000_000_000,0), (30_000_000_000,31_000_000_000,0)]
        result = list(blocks(frames,gaps,2))
        self.assertIn('interval=50.000',result[1])
        with self.assertRaises(ValueError):
            list(blocks(frames,gaps,3))
