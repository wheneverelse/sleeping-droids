import unittest

from gpu_depth_pair import opening, records, window
from test_issue_timing import capture
from test_route_memory import path


def fixture():
    frames = path('base')
    for n, f in enumerate(frames):
        on = int(n // 20 % 2 == 0)
        for r in f:
            r.update(resumed=0, tiny=0, breaks=0, privateBytes=0, rgbaMode=1, rgba=4, depth8Plan=2, zPlan=2,
                     depth8On=on, zOn=on, depth8Loads=on, zWrites=2*on)
            r['ns'] -= on * 100000
    return frames


class PairedDepth(unittest.TestCase):
    def test_schedule_and_direction(self):
        rows = list(records(fixture(), []))
        self.assertEqual(len(rows), 5*15)
        for r in rows:
            self.assertGreaterEqual(r['frame'] % 20, 2)
            self.assertEqual(r['depth8Loads'], 3*(r['block'] % 2))
        text = '\n'.join(window('dock', rows))
        self.assertIn('wins=30 meanGPU=-0.300', text)
        self.assertIn('equal=True matchPasses=False pairs=0 insufficient', text)

    def test_invalid_controls_and_transitions(self):
        for n, key, value in [(20, 'zWrites', 1), (22, 'depth8Loads', 1),
                              (2, 'depth8On', 0), (2, 'zPlan', 3), (3, 'rgbaMode', 0),
                              (4, 'privateBytes', 2), (6, 'zOn', 0)]:
            with self.subTest(key=key):
                frames = fixture()
                frames[n][0][key] = value
                with self.assertRaises(ValueError):
                    list(records(frames, []))

    def test_opening_budget(self):
        frames = fixture()
        frames[3][0]['ns'] = 40_000_000
        log = (capture(frames)/'cost.log').read_text()
        lines = list(opening(log))
        self.assertIn('summed GPU over budget=1', lines)
        self.assertIn('both over budget=0', lines)

    def test_require_active_paths(self):
        rows = list(records(fixture(), []))
        for r in rows:
            r['zWrites'] = 0
        with self.assertRaisesRegex(ValueError, 'activity'):
            list(window('dock', rows))

    def test_reverse(self):
        frames = fixture()
        for f in frames:
            for r in f:
                on = 1-r['depth8On']
                r.update(depth8Plan=1,zPlan=1,depth8On=on,zOn=on,
                         depth8Loads=on,zWrites=2*on)
        rows = list(records(frames, [], 1))
        self.assertTrue(rows)
        for r in rows:
            self.assertEqual(r['depth8Loads'],3*(r['block']%2))
        with self.assertRaises(ValueError):
            list(records(frames, [], 2))
