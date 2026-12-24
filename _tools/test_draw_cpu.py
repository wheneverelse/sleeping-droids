import unittest

from draw_cpu import FIELDS, PHASES, analyze, estimate, report
from test_issue_timing import capture, frame


def draw_frame(n):
    rows = frame(n)
    for r in rows:
        mode = r['rgbaMode']
        r.update(drawMode=mode, rgbaMode=0, rgba=0, attempts=320*mode,
                 samples=10*mode, copies=2*mode, clockCpu=1200*mode, copyCpu=2200*mode)
        r.update({k+'Cpu': 11000*mode for k in PHASES})
    return rows


class DrawCpuTests(unittest.TestCase):
    def test_scaling(self):
        rows = [draw_frame(200)[0]] * 20
        n, clock, costs, raw = estimate(rows)
        self.assertEqual((n, clock), (200, 100))
        self.assertAlmostEqual(costs['copy'], .002)
        self.assertAlmostEqual(costs['binding'], .32)
        self.assertAlmostEqual(raw, .352 * len(PHASES) + .0022)
        with self.assertRaises(ValueError):
            estimate(rows[:2])

    def test_round_trip(self):
        result = report(capture([draw_frame(n) for n in range(1000)]))
        self.assertEqual(result.count('mode=1'), 2)
        self.assertEqual(result.count('binding=0.320'), 3)

    def test_bad_rows(self):
        for key in FIELDS:
            f = draw_frame(0)
            f[0][key] = 1
            with self.assertRaises(ValueError):
                analyze([f])
        f = draw_frame(201)
        f[1]['samples'] = 9999
        with self.assertRaises(ValueError):
            analyze([f])

    def test_reject_changed_shader(self):
        frames = [draw_frame(n) for n in range(1000)]
        frames[200][0]['rgbaMode'] = 1
        with self.assertRaisesRegex(ValueError, 'resolve mode'):
            analyze(frames)

    def test_frame_opening_attempt_is_trimmed(self):
        frames = [draw_frame(n) for n in range(1000)]
        frames[400][0]['attempts'] = 1
        self.assertIn('slot 3', analyze(frames))
        frames[400][1]['attempts'] = 1
        with self.assertRaisesRegex(ValueError, 'disabled counters'):
            analyze(frames)
