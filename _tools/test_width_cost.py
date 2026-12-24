import unittest

from width_cost import summarize


def row(t, width):
    return f"HarbourWidth: end={t} width={width} faults=5 touched=6 cleared=7 staged=8\n"


class WidthTest(unittest.TestCase):
    def test_only_complete_intervals(self):
        text = row(10, 64) + row(20, 64) + row(30, 16) + row(40, 64)
        self.assertIn("1 intervals width=16 callbacks=5.00", summarize(text, 15, 35))
        for start, stop in ((10, 35), (21, 32)):
            with self.assertRaises(ValueError):
                summarize(text, start, stop)

    def test_reject_bad_evidence(self):
        for bad in (row(9, 64), row(20, 2), row(20, 64).replace("cleared=7", "cleared=3"),
                    row(20, 64).split(" staged")[0]):
            with self.assertRaises(ValueError):
                summarize(row(10, 64) + bad, 0, 40)
