import unittest
from route_memory import match, compare, phase, verify, SECOND
from test_issue_timing import frame


def path(name):
    frames = [frame(n) for n in range(100)]
    for f in frames:
        for r in f:
            r.update(rangeMode=1 if name == 'base' else 4, rgbaMode=int(name == 'both'),
                     rgba=4 if name == 'both' else 0, singleCalls=100, singleFast=100,
                     duplicateBytes=0, avoidedBytes=0, uploads=20, breaks=10, bytes=4096,
                     pairsFast=0 if name == 'base' else 20,
                     savedCalls=0 if name == 'base' else 20)
    return frames


class RouteMemory(unittest.TestCase):
    def test_validate_modes(self):
        for name in ('base','batch','both'):
            frames = path(name)
            verify(frames, name)
            frames[4][1]['avoidedBytes'] = 4096
            with self.assertRaisesRegex(ValueError,'overlap'):
                verify(frames,name)
        with self.assertRaises(ValueError):
            verify(path('batch'),'both')

    def test_time_and_draw_limits(self):
        a = dict(draws=(100,200,300), offset=0)
        b = dict(draws=(110,200,300), offset=SECOND//10)
        self.assertEqual(len(list(match([a,a],[b],True))), 1)
        b['offset'] += 1
        self.assertFalse(list(match([a],[b],True)))
        self.assertTrue(list(match([a],[b],False)))
        b['draws'] = (111,200,300)
        self.assertFalse(list(match([a],[b],False)))
        self.assertIn('insufficient', compare([a],[b],False))

    def test_capture(self):
        gaps = [(i*30_000_000+SECOND,(i+1)*30_000_000+SECOND,0) for i in range(100)]
        data = path('both')
        text,rows = phase(data,gaps,'both',SECOND,4*SECOND)
        self.assertIn('rgba=12.0', text)
        self.assertEqual(len(rows),80)
        self.assertIn('80 pairs',compare(rows,rows,True))
        with self.assertRaises(ValueError):
            phase(data,gaps[:50],'both',SECOND,4*SECOND)

    def test_private_indices_must_be_used_and_bounded(self):
        frames = path('base')
        for f in frames:
            for r in f:
                r.update(indexMode=1, direct=0, privateBytes=0)
        with self.assertRaisesRegex(ValueError,'no private'):
            verify(frames, 'base', private_index=True)
        frames[1][1].update(direct=1, privateBytes=4800)
        verify(frames, 'base', private_index=True)
        with self.assertRaises(ValueError):
            verify(frames, 'base')
        frames[1][1].update(privateBytes=16386)
        with self.assertRaisesRegex(ValueError,'size'):
            verify(frames, 'base', private_index=True)
