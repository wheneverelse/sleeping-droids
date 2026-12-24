import unittest

from range_matrix import ORDER, report, windows
from test_issue_timing import capture, frame


def create_frames():
    frames = [frame(n) for n in range(200*len(ORDER))]
    for n, rows in enumerate(frames):
        mode = ORDER[n//200]
        for r in rows:
            r.update(rangeMode=mode, singleCalls=100, singleFast=100 if mode else 0,
                     vertexRanges=50, savedCalls=10 if mode == 2 else 0, uploads=4,
                     breaks=1, resumed=1, bytes=4096, tiny=1, rgbaMode=0, rgba=0)
    return frames


class RangeMatrixTests(unittest.TestCase):
    def test_round_trip(self):
        text = report(capture(create_frames()))
        self.assertIn('mode 1-0', text)
        self.assertIn('mode 2-1', text)
        self.assertEqual(text.count('savedCalls=30.0'), 2)
        self.assertEqual(text.count(' pairs '), 8)

    def test_invalid_counts(self):
        frames = create_frames()
        for key, value in [('singleFast', 0), ('savedCalls', 51), ('rangeMode', 1),
                           ('rgbaMode', 1), ('indexMode', 1)]:
            row = frames[460][1]
            old = row[key]
            row[key] = value
            with self.assertRaises(ValueError):
                list(windows(frames))
            row[key] = old

    def test_missing_block(self):
        with self.assertRaisesRegex(ValueError, 'sequence'):
            list(windows(create_frames()[:-200]))

    def test_missing_submission(self):
        with self.assertRaisesRegex(ValueError, 'missing submission'):
            report(capture(create_frames(), 869))

    def test_short_single_comparison(self):
        frames = create_frames()[:665]
        for n, rows in enumerate(frames):
            mode = (n // 133) % 2
            for r in rows:
                r.update(rangeMode=mode, singleFast=100 if mode else 0, savedCalls=0)
        text = report(capture(frames), single=True)
        self.assertIn('mode 1-0', text)
        self.assertNotIn('mode 2-1', text)
        self.assertEqual(text.count(' pairs '), 5)
        with self.assertRaisesRegex(ValueError, 'sequence'):
            report(capture(frames))

    def test_draw_changes_block_unmatched_deltas(self):
        frames = create_frames()
        for f in frames[400:600]:
            f[0]['draws'] += 1000
        text = report(capture(frames))
        self.assertIn('w3-w2 insufficient matches (0)', text)
        self.assertNotIn('w3-w2 0 pairs', text)


def page_frames():
    modes = (1, 4, 3, 2, 3, 4, 1)
    frames = create_frames()[:700]
    for i, rows in enumerate(frames):
        mode = modes[i//100]
        for r in rows:
            r.update(rangeMode=mode, singleFast=100, savedCalls=10 if mode >= 2 else 0,
                     duplicateBytes=4096 if mode >= 2 else 0,
                     avoidedBytes=4096 if mode >= 3 else 0,
                     pairsFast=9 if mode == 4 else 0)
    return frames


class PageMatrixTests(unittest.TestCase):
    def test_device_windows(self):
        text = report(capture(page_frames()), pages=True)
        for label in ('mode 4-1', 'mode 3-2', 'mode 4-3'):
            self.assertIn(label, text)
        self.assertEqual(text.count('avoidedBytesKiB=12.0'), 4)
        self.assertEqual(text.count('pairsFast=27.0'), 2)

    def test_page_guards(self):
        for i,key,value in ((330,'avoidedBytes',4096), (225,'pairsFast',1),
                            (425,'avoidedBytes',0), (150,'duplicateBytes',-1)):
            frames = page_frames()
            frames[i][0][key] = value
            with self.assertRaises(ValueError):
                list(windows(frames, pages=True))
        frames = page_frames()
        for f in frames[100:200]:
            for r in f:
                r['pairsFast'] = 0
        with self.assertRaisesRegex(ValueError,'pair path inactive'):
            list(windows(frames,pages=True))

    def test_pair_repeat(self):
        frames = page_frames()[:665]
        for i, rows in enumerate(frames):
            active = (i // 133) % 2
            for r in rows:
                r.update(rangeMode=4 if active else 1, savedCalls=10*active,
                         duplicateBytes=4096*active, avoidedBytes=4096*active,
                         pairsFast=10*active)
        text = report(capture(frames), pair=True)
        self.assertIn('mode 4-1', text)
        self.assertIn('reverse 4-1', text)
        self.assertEqual(text.count(' pairs '), 6)
        with self.assertRaisesRegex(ValueError, 'conflicting'):
            list(windows(frames,pair=True,pages=True))
