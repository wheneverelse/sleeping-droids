from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import capture_cost

from capture_cost import combine, select_layer
from frame_cost import parse, summarize
from harbour_frames import latency_rows


def event(seq, end, extra=True):
    text = (f"end={end} dt=10000 draws=300 draw=4500 copies=5 copy=10 queries=1 query=5 "
            "fulls=0 full=0 bytes=0 fences=1 fence=5 pipe=1800 tex=1500 swap=1000")
    if extra:
        text += (f" seq={seq} cpu=3000 rings=1 ring=4100 regs=0 reg=0 fasts=1 fast=500 "
                 "fastbytes=120 misses=1 invs=0 inv=0 invbytes=0")
    return text


def snapshot(*times):
    return "8333333\n" + "".join(f"0 {t*10000000} {t*10000000-100}\n" for t in times)


class TimingTests(unittest.TestCase):
    def test_display_only_without_logcat(self):
        target = "SurfaceView[com.rexauto.port.harbour/game](BLAST)#25"
        returns = ["42", target, snapshot(1, 2), snapshot(2, 3, 4), "42", target]
        capture_cost.PRIVATE.mkdir(exist_ok=True)
        with (
            tempfile.TemporaryDirectory(dir=capture_cost.PRIVATE) as tmp,
            patch.object(capture_cost, "PRIVATE", Path(tmp)),
            patch.object(capture_cost, "shell", side_effect=returns),
            patch("capture_cost.time.monotonic", side_effect=[0, .1, 1]),
            patch("capture_cost.time.sleep"),
            patch("builtins.print"),
            patch("capture_cost.subprocess.Popen") as popen,
        ):
            capture_cost.capture(1, display_only=True)
            popen.assert_not_called()
            folder, = Path(tmp).iterdir()
            self.assertTrue((folder / "latency.txt").exists())
            self.assertFalse((folder / "cost.log").exists())

    def test_logging_stops_on_bad_capture(self):
        capture_cost.PRIVATE.mkdir(exist_ok=True)
        with (
            tempfile.TemporaryDirectory(dir=capture_cost.PRIVATE) as tmp,
            patch("capture_cost.subprocess.Popen") as popen,
        ):
            with self.assertRaisesRegex(ValueError, "layer changed"):
                with capture_cost.probes(Path(tmp), "42"):
                    raise ValueError("layer changed")
            proc = popen.return_value
            proc.terminate.assert_called_once()
            proc.wait.assert_called_once_with(timeout=3)
            command = popen.call_args.args[0]
            self.assertIn("--pid=42", command)
            self.assertIn("HarbourWidth:E", command)
            self.assertIn("HarbourMap:E", command)

    def test_phase_coverage(self):
        phases = (" phases=1 prim=100 rt=230 bind=100 ranges=700 lock=400 upload=2"
                  " opening=30 submit=100 replay=60 queue=30 submits=2 uploads=5 requests=11")
        record = event(1, 10000000)
        report = summarize(parse(record + phases))
        for name in ("lock", "replay", "submits 2", "requests 11"):
            self.assertIn(name, report)
        self.assertNotIn("replay", summarize(parse(record + " phases=0 replay=0")))
        with self.assertRaises(ValueError):
            parse(record + phases.replace(" lock=400", ""))
        with self.assertRaises(ValueError):
            summarize(parse(record + phases + "\n" + event(2, 20000000)))

    def test_select_process_layer(self):
        target = "SurfaceView[com.rexauto.port.harbour/com.rexauto.port.MainActivity](BLAST)#25"
        listing = ("SurfaceView[other/other](BLAST)#24\nRequestedLayerState{" +
                   target + " parentId=0}\n" + target)
        self.assertEqual(select_layer(listing), target)
        with self.assertRaises(ValueError):
            select_layer(listing + "\n" + target + "1")

    def test_history_dedup_and_coverage(self):
        data = combine([snapshot(1, 2, 3), snapshot(2, 3, 4), snapshot(2, 3, 4),
                        snapshot(3, 4, 5, 6)])
        gaps, _ = latency_rows(data)
        self.assertEqual(gaps[0], (30000000, 40000000, 39999900))
        self.assertEqual(len(gaps), 3)
        rows = parse("\n".join("12-24 03:00:00.321 100 101 W HarbourCost: " + event(n, n*10000000)
                               for n in (3, 4, 4, 5, 6, 7)))
        out = summarize(rows, gaps)
        for part in ("3 swaps", "100.0% display window", "misses 3", "100.00 presented FPS",
                     "ring", "cpu"):
            self.assertIn(part, out)

    def test_no_disjoint_or_frozen_rings(self):
        for other in (snapshot(5, 6), snapshot(1, 2, 3)):
            with self.assertRaises(ValueError):
                combine([snapshot(1, 2, 3), other])

    def test_old_log_and_unrelated_pid_messages(self):
        out = summarize(parse("driver: end=101\nW/HarbourCost( 123): " + event(1, 20000000, False)))
        self.assertIn("1 swaps", out)
        self.assertNotIn("fastbytes", out)

    def test_gaps_and_unavailable_cpu(self):
        out = summarize(parse((event(1, 10000000) + "\n" + event(3, 30000000)).replace("cpu=3000", "cpu=-1")))
        self.assertIn("Missing probe rows inside window: 1", out)
        self.assertIn("66.7%", out)
        self.assertIn("N/A", out)

    def test_reject_reset_truncation_and_overlap(self):
        for other in (event(1, 20000000), event(2, 15000000), event(2, 20000000)[:-5]):
            with self.assertRaises(ValueError):
                summarize(parse(event(1, 10000000) + "\n" + other))
