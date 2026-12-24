import unittest
from gpu_pairs import analyze


class PairTiming(unittest.TestCase):
    def setUp(self):
        self.frames = [[{}, {}, dict(frame=n, serial=3*n, draws=2048, ns=20000000)]
                       for n in range(60)]
        self.rows = [f"resolve={15*(i%12)},{i},9,0,160,45,1800,20000,10000" for i in range(48)]

    def test_summed_medians(self):
        result = analyze(self.frames, "\n".join(self.rows))
        self.assertIn("sampled 12 20.000 | ordinary 48 20.000", result)
        self.assertIn("all | summed medians ms dump 0.960 copy 0.480", result)

    def test_fail_closed(self):
        for rows in (self.rows[:-1], self.rows + self.rows[:1],
                     [self.rows[0].replace("20000,", "25000000,")] + self.rows[1:],
                     [self.rows[0].replace("0,0,9", "0,1,9")] + self.rows[1:]):
            with self.assertRaises(ValueError):
                analyze(self.frames, "\n".join(rows))
