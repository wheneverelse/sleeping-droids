import unittest

from odin_usage import summarize


class OdinUsageTests(unittest.TestCase):
    def test_cpu_normalized_over_cores(self):
        result = summarize("5 10 5 0 %\n6 130 45 29 %")
        self.assertIn("20.00 / 20.00", result)
        self.assertTrue(result.endswith("True"))
        self.assertTrue(summarize("5 10 5 0 %\n6 130 45 30 %").endswith("False"))
        self.assertTrue(summarize("5 10 5 0 %\n6 210 45 0 %").endswith("False"))

    def test_reject_incomplete_windows(self):
        for line in ("", "4 11 2 0 %", "6 1 1 3 %", "8 12 4 5 %", "6 11 4", "6 20 3 101 %"):
            with self.subTest(line=line), self.assertRaises(ValueError):
                summarize("5 10 2 2 %\n" + line)

    def test_optional_conditions(self):
        data = "5 10 2 2 % 342000000 0\n6 20 2 3 % 1100000000 2\n7 40 2 4 % 900000000 1"
        result = summarize(data)
        self.assertIn("342 / 900 / 1100", result)
        self.assertIn("thermal first / peak / last 0 / 2 / 1", result)
        self.assertTrue(result.endswith("True"))

    def test_reject_partial_or_invalid_conditions(self):
        for extra in ("", " 342", " -1 0", " 342000000 7", " 342000000 -1"):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                summarize("5 10 2 2 % 342000000 0\n6 20 2 3 %" + extra)

    def test_clock_weighting(self):
        data = "1 0 0 0 % 160000000 0\n2 5 0 75 % 734000000 0\n3 10 0 80 % 1100000000 0"
        result = summarize(data, max_mhz=1100)
        self.assertIn("GPU % 77.50 / 80.00",result)
        self.assertIn("clock-weighted GPU % mean / peak 65.00 / 80",result)
        with self.assertRaises(ValueError):
            summarize(data,max_mhz=800)
