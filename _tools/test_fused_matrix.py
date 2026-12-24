import unittest
from unittest.mock import MagicMock, Mock

from fused_matrix import TARGETS, gap_records, report, target_gaps, windows


class FusedTest(unittest.TestCase):
    def setUp(self):
        self.frames = []
        for n in range(900):
            mode = (n // 180) % 2
            self.frames.append([
                dict(serial=n*3+j, frame=n, close=int(j == 2),
                     issue=1_000_000_000+n*100_000_000//3+j,
                     ns=3_000_000-mode*(j+1)*100_000, draws=2100, passes=1, small=0, large=1,
                     directMode=3, indexMode=0, direct=0, fusedMode=mode,
                     imageLoads=14 if j == 2 else 0, wideLoads=int(j == 2),
                     fused=mode if j == 1 else 0)
                for j in range(3)])

    def enable_rgba8(self):
        for frame in self.frames:
            for row in frame:
                row.update(rgbaMode=row["fusedMode"], rgba=2*row["fused"],
                           fusedMode=1, fused=int(row["close"]))

    def test_rgba8_selection(self):
        self.enable_rgba8()
        self.assertEqual([b[0] for b in windows(self.frames, rgba8=True)], [0, 1, 0, 1, 0])
        with self.assertRaisesRegex(ValueError, "switch"):
            windows(self.frames)
        row = self.frames[1][0]
        for key, invalid in dict(fusedMode=0, rgbaMode=2, directMode=2, indexMode=1,
                                 direct=1, rgba=1, fused=-1, wideLoads=-1, imageLoads=-1).items():
            with self.subTest(key=key):
                old = row.pop(key)
                with self.assertRaises(ValueError):
                    windows(self.frames, rgba8=True)
                row[key] = invalid
                with self.assertRaises(ValueError):
                    windows(self.frames, rgba8=True)
                row[key] = old

    def test_rgba8_activity(self):
        self.enable_rgba8()
        for key, window, slot in (("rgba", 1, 1), ("rgba", 3, 1), ("fused", 0, 2),
                                  ("fused", 3, 2), ("imageLoads", 2, 2), ("wideLoads", 4, 2)):
            with self.subTest(key=key, window=window):
                rows = [f[slot] for f in self.frames[window*180+15:window*180+165]
                        if f[slot]["frame"] % 5]
                old = rows[0][key]
                for row in rows:
                    row[key] = 0
                with self.assertRaisesRegex(ValueError, "unexercised " + key):
                    windows(self.frames, rgba8=True)
                for row in rows:
                    row[key] = old

    def test_windows(self):
        blocks = windows(self.frames)
        self.assertEqual([b[0] for b in blocks], [0, 1, 0, 1, 0])
        self.assertEqual(blocks[1][3], self.frames[195:345])
        with self.assertRaisesRegex(ValueError, "switch"):
            windows(self.frames[:-180])
        with self.assertRaisesRegex(ValueError, "6 s"):
            windows(self.frames[60:])

    def test_selection(self):
        row = self.frames[1][0]
        for key, invalid in dict(fusedMode=2, directMode=1, indexMode=1, direct=1,
                                 fused=1, imageLoads=-1, wideLoads=-1).items():
            with self.subTest(key=key):
                old = row.pop(key)
                with self.assertRaises(ValueError):
                    windows(self.frames)
                row[key] = invalid
                with self.assertRaises(ValueError):
                    windows(self.frames)
                row[key] = old

    def test_ordinary_activity_per_window(self):
        for key, window, slot in (("imageLoads", 0, 2), ("wideLoads", 2, 2),
                                  ("fused", 1, 1), ("fused", 3, 1)):
            with self.subTest(key=key, window=window):
                rows = [f[slot] for f in self.frames[window*180+15:window*180+165]
                        if f[slot]["frame"] % 5]
                old = rows[0][key]
                for r in rows:
                    r[key] = 0
                with self.assertRaisesRegex(ValueError, "unexercised " + key):
                    windows(self.frames)
                for r in rows:
                    r[key] = old

    @staticmethod
    def telemetry(r):
        sn = r["serial"]
        phase = r["frame"] // 5 % 4
        pattern = "1,1,13200,0,0,1,0,250000" if r["fusedMode"] else "9,2,9944,0,0,2,0,550000"
        return (f"slices={sn} " + "0,0,0,0,0,0 "*8 + f"{r['ns']},0,3,0,2,0\n"
                f"gaps9={sn} {phase},{pattern}")

    def test_gap_tags_and_rotation(self):
        frame = self.frames[5]
        log = self.telemetry(frame[-1])
        self.assertEqual(target_gaps([frame], gap_records(log)), {9944: [550000], 13200: []})
        for mask in ("1,2,9944", "8,1,13200", "1,2,13200"):
            wrong = log.replace("9,2,9944", mask)
            self.assertEqual(target_gaps([frame], gap_records(wrong)), {9944: [], 13200: []})
        with self.assertRaises(ValueError):
            target_gaps([frame], gap_records(log.replace(" 1,9,", " 0,9,")))

    def capture(self, gaps=True):
        lines = [" ".join(f"{k}={v}" for k, v in r.items()) for f in self.frames for r in f]
        if gaps:
            lines.extend(self.telemetry(f[-1]) for f in self.frames[::5])
        folder = MagicMock()
        folder.__truediv__.side_effect = {"cost.log": Mock(), "latency.txt": Mock()}.__getitem__
        (folder / "cost.log").read_text.return_value = "\n".join(lines)
        (folder / "latency.txt").read_text.return_value = "16666667\n" + "\n".join(
            f"0 {f[0]['issue']} 0" for f in self.frames)
        markers = Mock()
        markers.read_text.return_value = ("0.1 E HarbourPresent: end=100000000\n"*30 +
            "".join(f"0.2 E HarbourLinear: {h} enabled=1\n" for h in TARGETS))
        return folder, markers

    def test_report(self):
        folder, markers = self.capture()
        output = report(folder, markers)
        self.assertEqual(output.count("30.00 FPS"), 5)
        self.assertEqual(output.count("imageLoads=1680 wideLoads=120 fused=120"), 2)
        self.assertIn("overall on minus off | 240 pairs", output)
        self.assertEqual(output.count("sum -0.600 ms | median slot changes ms -0.100 -0.200 -0.300"), 5)
        self.assertIn("9944 groups median gap 550.00 us (n=29)", output)
        self.assertEqual(output.count("9944 groups median gap 550.00 us (n=30)"), 2)
        self.assertIn("overall fusedMode=0 | dump+copy 9944 groups median gap 550.00 us (n=89)", output)
        self.assertIn("overall fusedMode=1 | fused 13200 groups median gap 250.00 us (n=60)", output)
        self.assertEqual(output.count("13200 groups median gap 250.00 us (n=30)"), 2)
        markers.read_text.return_value = markers.read_text.return_value.replace("enabled=1", "enabled=0")
        with self.assertRaisesRegex(ValueError, "shaders"):
            report(folder, markers)

    def test_missing_serial(self):
        folder, markers = self.capture(gaps=False)
        cost = folder / "cost.log"
        cost.read_text.return_value = "\n".join(
            line for line in cost.read_text().splitlines() if not line.startswith("serial=754 "))
        with self.assertRaisesRegex(ValueError, "missing submission"):
            report(folder, markers)
        with self.assertRaisesRegex(ValueError, "specified missing"):
            report(folder, markers, 755)
        output = report(folder, markers, 754)
        self.assertIn("239 pairs", output)
        self.assertIn("median gap unavailable", output)

    def test_rgba8_report(self):
        self.enable_rgba8()
        folder, markers = self.capture()
        cost = folder / "cost.log"
        # Mix depth, multi-dispatch and lighting gaps in each on window.
        lines = cost.read_text().splitlines()
        patterns = ("4,1,8272", "9,2,16544", "1,1,13200", "1,2,21472", "1,2,26400")
        for i, line in enumerate(lines):
            if line.startswith("gaps9="):
                frame = int(line.split()[0].split("=")[1]) // 3
                if self.frames[frame][0]["rgbaMode"]:
                    lines[i] = line.replace("1,1,13200", patterns[frame // 5 % 5])
        cost.read_text.return_value = "\n".join(lines)
        output = report(folder, markers, rgba8=True)
        self.assertIn("Warning", output)
        for term in ("depth", "mixed", "lighting"):
            self.assertIn(term, output)
        self.assertNotIn("fused 13200", output)
        for groups in (8272, 16544, 13200, 21472, 26400):
            self.assertIn(f"overall rgbaMode=1 | {groups} groups median gap 250.00 us (n=12)", output)
        self.assertIn("overall rgbaMode=0 | 8272 groups median gap unavailable (n=0)", output)
        self.assertEqual(output.count("30.00 FPS"), 5)
        self.assertEqual(output.count("imageLoads=1680 wideLoads=120 fused=120 rgba=240"), 2)
        self.assertIn("overall on minus off | 240 pairs", output)
        self.assertEqual(output.count("sum -0.600 ms | median slot changes ms -0.100 -0.200 -0.300"), 5)
        cost.read_text.return_value = cost.read_text().replace("4,1,8272,", "4,0,8272,")
        with self.assertRaisesRegex(ValueError, "invalid command counts"):
            report(folder, markers, rgba8=True)

    def test_rgba8_no_gap_telemetry(self):
        self.enable_rgba8()
        output = report(*self.capture(gaps=False), rgba8=True)
        self.assertIn("gap telemetry unavailable", output)
        self.assertNotIn("(n=0)", output)
