import unittest
from driver_pairs import match


def frame(passes=20, draws=100, size=8192, ns=100):
    return [{}, dict(passes=passes, draws=draws, bytes=size, ns=ns), {}]


class DriverPairs(unittest.TestCase):
    def test_bounds_and_no_reuse(self):
        a = frame()
        b = frame(30, 110, 8192 + 256 * 1024)
        self.assertEqual(list(match([a, a], [b], 1)), [(a[1], b[1])])
        for bad in [frame(31), frame(draws=89), frame(size=8193 + 256 * 1024)]:
            self.assertEqual(list(match([a], [bad], 1)), [])

    def test_selection_ignores_time(self):
        a = frame()
        slow = frame(ns=5000)
        fast = frame(21, ns=10)
        self.assertEqual(list(match([a], [fast, slow], 1)), [(a[1], slow[1])])

    def test_queue_and_display_separate(self):
        from driver_pairs import cadence
        log = "\n".join(f"present={i} end={i*30000000} guest={i} result=0 us=20"
                        for i in [1, 2, 3])
        gaps = [(0, 40000000, None), (40000000, 100000000, None)]
        result = cadence(log, gaps, 10000000)
        self.assertIn("queue returns 30.00 | display 60.00", result)
        self.assertIn("{4: 1, 6: 1}", result)
