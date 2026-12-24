import unittest
from gpu_merge import records, window
from test_route_memory import path


def fixture(active=True):
    frames = path('base')
    for n, f in enumerate(frames):
        mode = int(n//31%2 and n%5 != 0)
        for r in f:
            r.update(mergeMode=mode, mergeCandidates=1, merged=mode*int(active), privateBytes=0,
                     rgbaMode=1, rgba=4, depth8Plan=3, depth8On=1, depth8Loads=1,
                     zPlan=3, zOn=1, zWrites=2)
            r['ns'] -= 100000*r['merged']
    return frames


class Merge(unittest.TestCase):
    def test_coverage(self):
        rows = list(records(fixture(), []))
        self.assertTrue(all(r['frame']%31 >= 2 and r['frame']%5 for r in rows))
        for r in rows:
            self.assertEqual(r['replayed'], 0 if r['block']%2 else 3)
        self.assertIn('suppress timing', list(window('dock', list(records(fixture(False), []))))[-1])

    def test_schedule(self):
        for frame, key, value in [(34, 'mergeMode', 0), (35,'mergeMode',1), (36,'merged',2),
                                  (37,'mergeCandidates',0), (4,'merged',1), (3,'privateBytes',4)]:
            with self.subTest(frame=frame,key=key):
                frames = fixture()
                frames[frame][0][key] = value
                with self.assertRaises(ValueError):
                    list(records(frames, []))
