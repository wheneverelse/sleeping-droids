import csv
from io import StringIO
from pathlib import Path
import sqlite3
import unittest

from harbour_frames import PENDING, present_summary, profile_summary, report_summary

LATENCY = f"""16666667
0 0 0
1 100000000 90000000
2 116666667 110000000
2 116666667 110000000
3 216666667 196666667
4 {PENDING} 0
"""
PROFILE = """harbour profile (last 36 s window; rewritten every 20 s)
samples: 42 in window, dropped 1
threads (CPU% of one core):
  85.5%  SDLThread
  94.5%  AK::IOThread (F
  94.5%  AK::IOThread (F
  20.0%  private-path
by module:
  51.2%  libc.so
  48.8%  private-path
top functions (guest):
  0.2%  sub_82BB83F0
  0.1%  __imp__sub_82BB83F0
  3.2%  private-path
"""


def export(*rows):
    return [dict(schema=1, scene="Follow Naz", symptom="Slow frames", disc="76B40B17",
                 model="private-path", limit=60,
                 samples=[dict(ms=ms, fps=fps, cpu=30, gpu=gpu) for ms, fps, gpu in rows])]


class ReportTest(unittest.TestCase):
    def test_weighted_tail_missing_and_duplicate(self):
        reports = export((1000, 10, 5), (1000, 60, 0), (3000, 20, None), (2000, None, 100))
        out = report_summary(reports * 2, 3)
        self.assertEqual(out.count("Export #"), 1)
        for part in ("30.00 | known 4000/6000 ms", "[-5000, -2000)", "gpu N/A (0/1)",
                     "gpu 0.00 (1/1)"):
            self.assertIn(part, out)
        self.assertNotIn("private-path", out)

    def test_unavailable_breaks_zero_streak(self):
        out = report_summary(export((700, 0, None), (200, None, None), (600, 0, 0)), 10)
        self.assertIn("zero run 700 ms", out)
        missing = report_summary(export((800, None, None)), 1)
        self.assertIn("N/A | known 0/800", missing)
        self.assertNotIn("zero run", missing)

    def test_present_and_handoff(self):
        data = export((1000, 60, 15), (2000, 60, 30))
        data[0]["limit"] = None
        a, b = data[0]["samples"]
        a.update(presentFps=30, handoffMs=None)
        b.update(presentFps=15, handoffMs=11.4)
        summary = report_summary(data, 2)
        self.assertIn("queue presents/s 20.00", summary)
        self.assertIn("handoff means 11.40 ms | known 1/2", summary)
        b["handoffMs"] = -1
        with self.assertRaises(ValueError):
            report_summary(data, 2)

    def test_bad_metrics(self):
        for row in [(0, 10, None), (1, float("nan"), 5), (4, 4, 101), (1, True, 0)]:
            with self.assertRaises(ValueError):
                report_summary(export(row), 1)

    def test_profile_keeps_duplicates_and_filters_names(self):
        out = profile_summary(PROFILE)
        self.assertEqual(out.count("AK::IOThread 94.5%"), 2)
        self.assertIn("sub_82BB83F0 0.3%", out)
        self.assertNotIn("private-path", out)
        with self.assertRaises(ValueError):
            profile_summary(PROFILE.split("by module")[0])


class DisplayTest(unittest.TestCase):
    def test_gap_split_and_invalid_rows(self):
        out = present_summary(LATENCY)
        for part in ("2 intervals", "17.14 presented fps", "3 ignored", "p50 16.667",
                     "p95 100.000", ">25 ms 1/2", "80.000 / 20.000",
                     "Regular | ready known 1/1 | already ready 0 | median before ready 10.00",
                     "Long | ready known 1/1 | already ready 0 | median before ready 80.00"):
            self.assertIn(part, out)

    def test_ready_before_gap_and_missing(self):
        for ready, expected in [(1, "0.000 / 100.000"), (PENDING, "N/A"), (220000000, "N/A")]:
            out = present_summary(LATENCY.replace("196666667", str(ready)))
            self.assertIn("before / after ready " + expected, out)

    def test_bad_snapshots(self):
        for data in ("", "1\n1 4 3", LATENCY + "1 4 3", LATENCY + LATENCY):
            with self.assertRaises(ValueError):
                present_summary(data)

    def test_saved_trace_query_and_clipping(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.executescript("""
            CREATE TABLE process(upid, name);
            CREATE TABLE thread(utid, upid, name);
            CREATE TABLE thread_state(utid, ts, dur, state);
            INSERT INTO process VALUES (1, 'com.rexauto.port.harbour:game'),
                                      (2, 'com.rexauto.port.harbour');
            INSERT INTO thread VALUES (10,1,'GPU Commands (F'), (11,2,'SDLThread'),
                                      (12,1,'Main XThread');
            INSERT INTO thread_state VALUES
                (10, 220000000, 20000000, 'D'), (10, 100000000, 50000000, 'Running'),
                (10, 150000000, 10000000, 'R+'), (10, 160000000, 60000000, 'S'),
                (11, 130000000, 60000000, 'Running'), (12, 130000000, 30000000, 'R'),
                (12, 160000000, -1, 'Running');
        """)
        rows = db.execute(Path(__file__).with_name("harbour_states.sql").read_text())
        stream = StringIO()
        writer = csv.writer(stream)
        writer.writerow([col[0] for col in rows.description])
        writer.writerows(rows)
        stream.seek(0)
        out = present_summary(LATENCY, stream, 13333333)
        self.assertIn("GPU Commands / 10 | 20.000 | 10.000 | 60.000 | 10.000 | 0.000 | 0.000", out)
        self.assertIn("Main XThread / 12 | 0.000 | 30.000 | 0.000 | 0.000 | 0.000 | 70.000", out)
        self.assertNotIn("SDLThread", out)

    def test_require_clock_and_unambiguous_overlap(self):
        data = "upid,utid,thread,ts,dur,state\n1,2,test,120000000,100,Running\n"
        for rows, offset in [(data, None), (data, 999999999),
                             (data + "2,3,test,120000000,100,S\n", 0),
                             (data + "1,2,test,120000000,100,S\n", 0)]:
            with self.assertRaises(ValueError):
                present_summary(LATENCY, StringIO(rows), offset)


if __name__ == "__main__":
    unittest.main()
