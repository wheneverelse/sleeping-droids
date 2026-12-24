import unittest
from upload_split import split, metrics


class UploadSplit(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(end=i*10000000, dt=10000, seq=i, phases=1, draws=4000,
                          submits=4, uploads=100 + 300*(i%2), submit=5000,
                          replay=2000 + 1000*(i%2), queue=100) for i in range(1,9)]
        self.gaps = [(0,80000000,None)]

    def test_paired_cost_moves(self):
        report = split(self.rows, self.gaps)
        self.assertIn("4/4 adjacent pairs", report)
        self.assertEqual(report.split("Paired Δ")[1].splitlines()[0].split()[-3:],
                         ["1.00", "-1.00", "0.00"])

    def test_window_and_workload(self):
        self.rows[2]["draws"] += 12
        self.rows[3]["submits"] = 3
        report = split(self.rows, [(10000000,70000000,None)])
        self.assertIn("5/6 swaps", report)
        self.assertIn("1/1 adjacent pairs", report)

    def test_missing_swap(self):
        del self.rows[3]
        with self.assertRaises(ValueError):
            split(self.rows, self.gaps)

    def test_bad_nesting(self):
        self.rows[0]["submit"] = 1
        with self.assertRaises(ValueError):
            metrics(self.rows[0])
