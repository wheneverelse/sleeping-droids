import unittest

from harbour_targets import analyze, merge_snapshots


def report(rate=30, n=30):
    return dict(schema=1, disc="76B40B17", scene="Follow Naz", symptom="Slow frames",
                limit=rate, samples=[dict(ms=1000, fps=rate, cpu=19, gpu=29) for _ in range(n)])


def snapshot(start, stop, fps=30):
    return "16666667\n" + "".join(
        f"0 {1_000_000_000 + round(i * 1e9 / fps)} 0\n" for i in range(start, stop))


class TargetTest(unittest.TestCase):
    def test_targets_keep_raw_index_and_ignore_duplicates(self):
        out = analyze([report(0), report(), report(), report(60)])
        self.assertIn("Export #2", out)
        self.assertIn("Export #4", out)
        self.assertNotIn("Export #3", out)
        self.assertIn("below 27 fps | within screen", out)
        self.assertIn("below 54 fps | within screen", out)
        self.assertEqual(out.count("all samples below 30%"), 2)
        self.assertIn("Fan and thermal stability unknown", out)
        self.assertIn("Presentation intervals unavailable", out)

    def test_strict_load_and_missing(self):
        data = report()
        data["samples"][0].update(cpu=30, gpu=None, fps=None)
        out = analyze([data])
        self.assertIn("1 samples >=30% | exceeded", out)
        self.assertIn("known 29/30 | 0 samples >=30% | incomplete", out)
        self.assertIn("29000/30000 ms known", out)
        self.assertNotIn("within screen", out)

    def test_tail_keeps_whole_samples(self):
        data = report(n=31)
        data["samples"][0].update(fps=0, cpu=99)
        data["samples"][-1].update(ms=1100)
        out = analyze([data])
        self.assertIn("last 30.100 s", out)
        self.assertIn("Guest 30.00", out)
        self.assertNotIn("99.00%", out)

    def test_coarse_short_and_stalled(self):
        self.assertNotIn("within screen", analyze([report(n=29)]))
        data = report()
        data["samples"][-1]["ms"] = 3000
        self.assertIn("Sampling gap", analyze([data]))
        data = report()
        data["samples"][-1]["fps"] = 0
        self.assertIn("1000 ms below 27 fps | outside screen", analyze([data]))

    def test_rolling_snapshots_30_and_60(self):
        for rate in (30, 60):
            snapshots = [snapshot(i, i + 101, rate) for i in range(0, rate * 30, 100)]
            out = analyze([report(rate)], index=1, snapshots=snapshots)
            self.assertIn(f"{rate*30} intervals | within screen", out)
            self.assertIn(">1.5 periods 0", out)

    def test_hitch_can_hide_in_average(self):
        raw = snapshot(0, 1801, 60)
        raw = "\n".join(raw.splitlines()[:20] + raw.splitlines()[23:])
        out = analyze([report(60)], index=1, snapshots=[raw])
        self.assertIn("Display 59.90", out)
        self.assertIn("1797 intervals | outside screen", out)
        self.assertIn(">=50 ms 1 (2.00/min)", out)

    def test_partial_snapshot_and_bad_inputs(self):
        raw = snapshot(1, 100)
        self.assertIn("99", analyze([report()], index=1, snapshots=[snapshot(0, 100)]))
        self.assertIn("98 intervals | incomplete", analyze([report()], index=1, snapshots=[raw]))
        with self.assertRaises(ValueError):
            analyze([report()], snapshots=[raw])
        for extra in (snapshot(101, 202), snapshot(2, 50), raw.replace("16666667", "8333333"),
                      snapshot(50, 151).replace("0 3000000000 0\n", "")):
            with self.assertRaises(ValueError):
                merge_snapshots([raw, extra])


if __name__ == "__main__":
    unittest.main()
