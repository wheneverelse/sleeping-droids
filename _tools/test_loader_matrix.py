import unittest
from unittest.mock import Mock

from loader_matrix import TARGETS, gap_records, report, target_gaps, windows


class LoaderTest(unittest.TestCase):
    def setUp(self):
        self.frames = []
        for i, mode in enumerate((0, 1, 3, 2, 0, 2, 3, 1, 0)):
            for n in range(135):
                frame = i*135+n
                self.frames.append([
                    dict(serial=frame*3+j, frame=frame, close=int(j == 2),
                         issue=1_000_000_000+frame*100_000_000//3+j,
                         ns=3_000_000-mode*100_000, draws=2100, passes=1, small=0, large=1,
                         loaderMode=mode, indexMode=0, direct=0,
                         loads64=(mode & 1) if j == 2 else 0,
                         loads32=(mode >> 1) if j == 2 else 0)
                    for j in range(3)])

    def test_trim_and_switches(self):
        blocks = windows(self.frames)
        self.assertEqual(len(blocks), 9)
        self.assertEqual(blocks[0][3], self.frames[15:120])
        with self.assertRaisesRegex(ValueError, "switch"):
            windows(self.frames[:-135])
        with self.assertRaisesRegex(ValueError, "4.5"):
            windows(self.frames[60:])

    def test_invalid_selection(self):
        row = self.frames[1][0]
        for key in ("loaderMode", "indexMode", "direct", "loads64", "loads32"):
            with self.subTest(key=key):
                value = row.pop(key)
                with self.assertRaises(ValueError):
                    windows(self.frames)
                row[key] = 1
                with self.assertRaises(ValueError):
                    windows(self.frames)
                row[key] = value
        for f in self.frames[270:405]:
            f[-1]["loads32"] = 0
        with self.assertRaisesRegex(ValueError, "unexercised loads32"):
            windows(self.frames)

    def test_gap_rotation(self):
        log = ("slices=2 " + "0,0,0,0,0,0 "*8 + "3000000,0,4,0,5,0\n"
               "gaps9=2 0,16,4,2727,0,4,9,0,600000 4,16,1,836,0,1,2,0,123000")
        self.assertEqual(target_gaps(self.frames[:1], gap_records(log)),
                         {2727: [600000], 836: [123000]})
        with self.assertRaises(ValueError):
            target_gaps(self.frames[:1], gap_records(log.rsplit(" ", 1)[0]))

    def test_report(self):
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
        output = report(Capture(), markers)
        self.assertEqual(output.count("30.00 FPS"), 9)
        self.assertIn("2727 groups median gap unavailable", output)
        self.assertIn("median slot changes ms -0.300 -0.300 -0.300", output)
        markers.read_text.return_value = markers.read_text.return_value.replace("enabled=1", "enabled=0")
        with self.assertRaisesRegex(ValueError, "shaders"):
            report(Capture(), markers)
