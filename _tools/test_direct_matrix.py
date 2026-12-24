import unittest
from unittest.mock import Mock

from direct_matrix import TARGETS, gap_records, report, target_gaps, windows


class DirectTest(unittest.TestCase):
    def setUp(self):
        self.make_frames()

    def make_frames(self, wide=False):
        self.frames = []
        order = (0, 2, 3, 1, 0, 1, 3, 2, 0) if wide else (0, 1, 0, 1, 0)
        for i, mode in enumerate(order):
            for n in range(180):
                frame = i*180+n
                self.frames.append([
                    dict(serial=frame*3+j, frame=frame, close=int(j == 2),
                         issue=1_000_000_000+frame*100_000_000//3+j,
                         ns=3_000_000-mode*100_000, draws=2100, passes=1, small=0, large=1,
                         directMode=mode, indexMode=0, direct=0,
                         imageLoads=(mode & 1)*4 if j == 2 else 0)
                    for j in range(3)])
                if wide:
                    for row in self.frames[-1]:
                        row["wideLoads"] = (mode & 2) if row["close"] else 0

    def test_wide_selection(self):
        self.make_frames(wide=True)
        with self.assertRaises(ValueError):
            windows(self.frames)
        with self.assertRaisesRegex(ValueError, "switch"):
            windows(self.frames[:-180], wide=True)
        for index, key, value in ((180, "imageLoads", 1), (540, "wideLoads", 1),
                                  (360, "wideLoads", -1), (0, "wideLoads", None),
                                  (180, "directMode", 4)):
            with self.subTest(index=index, key=key, value=value):
                row = self.frames[index][0]
                old = row.pop(key)
                if value is not None:
                    row[key] = value
                with self.assertRaises(ValueError):
                    windows(self.frames, wide=True)
                row[key] = old

    def test_wide_requires_each_bit_in_each_ordinary_window(self):
        for key in ("imageLoads", "wideLoads"):
            with self.subTest(key=key):
                self.make_frames(wide=True)
                for frame in self.frames[1095:1245]:
                    if frame[0]["frame"] % 5:
                        frame[-1][key] = 0
                with self.assertRaisesRegex(ValueError, "unexercised " + key):
                    windows(self.frames, wide=True)

    def test_trim_and_switches(self):
        blocks = windows(self.frames)
        self.assertEqual(len(blocks), 5)
        self.assertEqual(blocks[0][3], self.frames[15:165])
        with self.assertRaisesRegex(ValueError, "switch"):
            windows(self.frames[:-180])
        with self.assertRaisesRegex(ValueError, "6 s"):
            windows(self.frames[60:])

    def test_invalid_selection(self):
        row = self.frames[1][0]
        for key in ("directMode", "indexMode", "direct", "imageLoads"):
            with self.subTest(key=key):
                value = row.pop(key)
                with self.assertRaises(ValueError):
                    windows(self.frames)
                row[key] = 1
                with self.assertRaises(ValueError):
                    windows(self.frames)
                row[key] = value
        for f in self.frames[540:720]:
            f[-1]["imageLoads"] = 0
        with self.assertRaisesRegex(ValueError, "unexercised imageLoads"):
            windows(self.frames)

    def test_invalid_values(self):
        for key, value in (("directMode", 2), ("imageLoads", -1)):
            with self.subTest(key=key):
                row = self.frames[180][0]
                old = row[key]
                row[key] = value
                with self.assertRaises(ValueError):
                    windows(self.frames)
                row[key] = old

    def test_gap_rotation(self):
        log = ("slices=2 " + "0,0,0,0,0,0 "*8 + "3000000,0,4,0,5,0\n"
               "gaps9=2 0,16,4,2727,0,4,9,0,600000 4,16,1,836,0,1,2,0,123000")
        copies = {}
        self.assertEqual(target_gaps(self.frames[:1], gap_records(log), copies),
                         {2727: [600000], 836: [123000]})
        self.assertEqual(copies, {2727: [4], 836: [1]})
        with self.assertRaises(ValueError):
            target_gaps(self.frames[:1], gap_records(log.rsplit(" ", 1)[0]))

    def capture(self):
        log = "\n".join(" ".join(f"{k}={v}" for k, v in r.items())
                        for f in self.frames for r in f)
        latency = "16666667\n" + "\n".join(f"0 {f[0]['issue']} 0" for f in self.frames)
        folder = {"cost.log": Mock(), "latency.txt": Mock()}
        folder["cost.log"].read_text.return_value = log
        folder["latency.txt"].read_text.return_value = latency

        class Capture:
            def __truediv__(self, key):
                return folder[key]

        markers = Mock()
        markers.read_text.return_value = ("0.1 E HarbourPresent: end=100000000\n"*30 +
            "".join(f"0.2 E HarbourLinear: {h} enabled=1\n" for h in TARGETS))
        return Capture(), markers

    def test_wide_report(self):
        self.make_frames(wide=True)
        for frame in self.frames[900:]:
            frame[-1]["ns"] += frame[-1]["directMode"] * 100_000
        output = report(*self.capture(), wide=True)
        self.assertEqual(output.count("30.00 FPS"), 9)
        self.assertEqual(output.count("imageLoads=480 wideLoads=240"), 2)
        self.assertEqual(output.count("836 groups median gap unavailable"), 9)
        for label, count, scale in (("overall", 240, -.25), ("first half", 120, -.3),
                                    ("second half", 120, -.2)):
            for a, b in ((2, 0), (3, 1), (1, 0), (3, 0)):
                self.assertIn(f"{label} | mode {a} minus {b} | {count} pairs | "
                              f"matched median change in summed GPU time {(a-b)*scale:+.3f} ms",
                              output)

    def test_wide_rejects_unmatched_half(self):
        self.make_frames(wide=True)
        for frame in self.frames[1260:1440]:
            frame[-1]["draws"] += 100
        with self.assertRaisesRegex(ValueError, "insufficient draw matches for second half"):
            report(*self.capture(), wide=True)

    def test_report(self):
        capture, markers = self.capture()
        cost = capture / "cost.log"
        log = cost.read_text.return_value
        output = report(capture, markers)
        self.assertEqual(output.count("30.00 FPS"), 5)
        self.assertIn("2727 groups median gap unavailable", output)
        self.assertIn("median slot changes ms -0.100 -0.100 -0.100", output)
        self.assertEqual(output.count("imageLoads=480"), 2)
        self.assertIn("on minus generic | 240 pairs", output)
        self.assertIn("matched median change in summed GPU time -0.300 ms", output)
        self.assertEqual(output.count("pairs | sum -0.300 ms"), 4)
        self.assertEqual(output.count("over 50 ms 0/"), 5)
        cost.read_text.return_value = "\n".join(
            line for line in log.splitlines() if not line.startswith("serial=754 "))
        with self.assertRaisesRegex(ValueError, "missing submission"):
            report(capture, markers)
        with self.assertRaisesRegex(ValueError, "specified missing"):
            report(capture, markers, 755)
        self.assertIn("239 pairs", report(capture, markers, 754))
        cost.read_text.return_value = log
        markers.read_text.return_value = markers.read_text.return_value.replace("enabled=1", "enabled=0")
        with self.assertRaisesRegex(ValueError, "shaders"):
            report(capture, markers)
