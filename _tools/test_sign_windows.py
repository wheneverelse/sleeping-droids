import unittest
from sign_windows import summarize


class SignWindowsTest(unittest.TestCase):
    def test_exact_keys_and_boundaries(self):
        rows = ["8.0 12 13 E HarbourSigns: ab 1 0 1 32 aa 1 0",
                "9.0 12 13 E HarbourSigns: ab 2 3 2 28 aa 1 0",
                "9.0 12 13 E HarbourSigns: ab 2 3 2 4 aa 1 ff",
                "10.0 12 13 E HarbourSigns: ab 3 0 1 32 bb 1 0"]
        counts, changes = summarize(rows, 9, 10)
        self.assertEqual(changes["ab"], 3)
        self.assertEqual(counts["ab"][("aa", "1", "0")], 28)
        self.assertEqual(sum(counts["ab"].values()), 32)
        with self.assertRaises(ValueError):
            summarize(rows[2:])
        with self.assertRaises(ValueError):
            summarize(rows + rows)
