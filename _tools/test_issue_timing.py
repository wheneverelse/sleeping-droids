import unittest
from unittest.mock import MagicMock, Mock

from issue_timing import analyze, report, samples, summarize

MS = 1_000_000


def frame(n):
    mode = n // 200 % 2
    return [
        dict(serial=3*n+j, frame=n, close=int(j == 2),
             issue=(1000+30*n+10*j)*MS, issueCpu=(500+18*n+6*j)*MS,
             replayNs=(2+mode)*MS, replayCpu=MS, submitNs=(j+1)*MS,
             submitCpu=(j+1)*MS//2, ns=(4-mode)*MS, draws=2100,
             passes=1, small=0, large=1, directMode=3, indexMode=0, direct=0,
             fusedMode=1, fused=1, rgbaMode=mode, rgba=mode, imageLoads=1, wideLoads=1)
        for j in range(3)]


def capture(frames, drop=None):
    folder = MagicMock()
    folder.__truediv__.side_effect = {"cost.log": Mock(), "latency.txt": Mock()}.__getitem__
    (folder / "cost.log").read_text.return_value = "\n".join(
        " ".join(f"{key}={value}" for key, value in r.items())
        for f in frames for r in f if r["serial"] != drop)
    (folder / "latency.txt").read_text.return_value = "16666667\n" + "\n".join(
        f"0 {f[0]['issue']} 0" for f in frames)
    return folder


class IssueTimingTest(unittest.TestCase):
    def setUp(self):
        self.frames = [frame(n) for n in range(1000)]

    def test_prior_close_and_slots(self):
        # Frame 0 is sampled but its submit is part of ordinary frame 1.
        self.frames[0][-1]["replayNs"] = 7*MS
        first, second, third, total = next(samples(self.frames[:2]))
        self.assertEqual([s["priorSubmit"] for s in (first, second, third)], [3*MS, MS, 2*MS])
        self.assertEqual(first["replay"], 2*MS)
        self.assertEqual(first["remainder"], 5*MS)
        self.assertEqual(first["remainderCpu"], 3500000)
        self.assertEqual(total["interval"], 30*MS)
        self.assertEqual(total["threadCpu"], 18*MS)
        self.assertEqual(total["wallResidual"], 12*MS)
        self.assertEqual(total["gpu"], 12*MS)

    def test_never_bridge_holes_or_nonclosing_rows(self):
        self.assertEqual(list(samples([frame(0), frame(2)])), [])
        self.frames[0][-1]["close"] = 0
        self.assertEqual(list(samples(self.frames[:2])), [])
        self.frames[2][-1]["draws"] = 1
        self.assertEqual(len(list(samples(self.frames[:6]))), 2)

    def test_frame_median_after_summing(self):
        for i in range(3):
            self.frames[i+1][i]["ns"] += 6*MS
        stats = summarize(list(samples(self.frames[:4])))
        self.assertEqual(sum(r["gpu"] for r in stats[:3]), 12*MS)
        self.assertEqual(stats[-1]["gpu"], 18*MS)

    def test_report(self):
        output = report(capture(self.frames))
        self.assertIn("rgbaMode=0 (off)", output)
        self.assertIn("rgbaMode=1 (on)", output)
        self.assertEqual(output.count("slot 3 | interval=10.000"), 2)
        self.assertEqual(output.count("frame | interval=30.000 threadCpu=18.000 wallResidual=12.000"), 2)
        self.assertIn("replay=9.000 replayCpu=3.000 priorSubmit=6.000 priorSubmitCpu=3.000", output)
        self.assertIn("gpu=-3.000", output)
        self.frames[20][1]["fusedMode"] = 0
        with self.assertRaisesRegex(ValueError, "fusedMode"):
            analyze(self.frames)

    def test_missing_serial_skips_next_interval(self):
        # Both 251 and 252 are ordinary. No frame 251 close survives verification.
        folder = capture(self.frames, 754)
        with self.assertRaisesRegex(ValueError, "missing submission"):
            report(folder)
        with self.assertRaisesRegex(ValueError, "specified missing"):
            report(folder, 755)
        baseline = analyze(self.frames)
        output = report(folder, 754)
        def count(text):
            return int(text.split("(on) | ")[1].split()[0])
        self.assertEqual(count(baseline) - count(output), 2)

    def test_negative_missing_and_backwards(self):
        row = self.frames[51][0]
        for key in ("issueCpu", "replayNs", "replayCpu", "submitNs", "submitCpu"):
            with self.subTest(key=key):
                old = row.pop(key)
                with self.assertRaises(ValueError):
                    analyze(self.frames)
                row[key] = -1
                with self.assertRaises(ValueError):
                    analyze(self.frames)
                row[key] = old
        for key in ("issueCpu", "issue"):
            old = row[key]
            row[key] = self.frames[50][-1][key] - 1
            with self.assertRaisesRegex(ValueError, "nonmonotone"):
                analyze(self.frames)
            row[key] = old

    def test_jitter_boundary(self):
        row = self.frames[51][0]
        row["replayCpu"] = row["replayNs"] + 99999
        analyze(self.frames)
        row["replayCpu"] += 1
        with self.assertRaises(ValueError):
            analyze(self.frames)
        row["replayCpu"] = 4500000
        row["replayNs"] = 7*MS + 99999
        self.assertEqual(next(samples(self.frames[50:52]))[0]["remainder"], 0)
        row["replayNs"] += 1
        with self.assertRaises(ValueError):
            analyze(self.frames)

    def test_remainder_cpu_exceeds_wall(self):
        row = self.frames[51][0]
        row["replayNs"] = 4*MS
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            analyze(self.frames)

    def test_issue_clock_jitter(self):
        row = self.frames[51][0]
        row["issueCpu"] = self.frames[50][-1]["issueCpu"] + 10*MS + 99999
        row["replayCpu"] = row["replayNs"]
        self.frames[50][-1]["submitCpu"] = 3*MS
        self.assertEqual(next(samples(self.frames[50:52]))[0]["wallResidual"], 0)
        row["issueCpu"] += 1
        with self.assertRaises(ValueError):
            next(samples(self.frames[50:52]))
