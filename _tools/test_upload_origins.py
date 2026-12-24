import unittest

from upload_origins import reconcile


class OriginsTest(unittest.TestCase):
    frames = [[dict(serial=9, uploads=2, breaks=1, bytes=8192)]]
    empty = " 0,0,0,0,0,0,0"
    line = "GPU origins=9" + empty + " 3,3,2,1,1,0,8192" + empty * 4

    def test_counts_only_in_window(self):
        rows = reconcile("origins=8\n" + self.line, self.frames)
        self.assertEqual(list(rows), [9])
        self.assertEqual(rows[9][1], (3, 3, 2, 1, 1, 0, 8192))

    def test_missing_duplicate_partial(self):
        for text in ("", self.line + "\n" + self.line, self.line.rsplit(" ", 1)[0]):
            with self.assertRaises(ValueError):
                reconcile(text, self.frames)

    def test_wrong_totals_and_impossible_repeats(self):
        for replacement in ("3,1,1,0,8192", "2,0,1,0,8192", "2,1,1,0,4096", "2,1,2,0,8192"):
            with self.assertRaises(ValueError):
                reconcile(self.line.replace("2,1,1,0,8192", replacement), self.frames)
