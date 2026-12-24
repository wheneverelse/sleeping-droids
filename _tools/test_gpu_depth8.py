import unittest
from gpu_depth8 import verify


class Depth8(unittest.TestCase):
    def test_schedule(self):
        for plan in (1,2):
            for frame in range(80):
                on = ((frame//20)+plan)%2 == 0
                row = dict(depth8Plan=plan, frame=frame, depth8On=on, depth8Loads=int(on)*3)
                self.assertEqual(verify(row,plan),on)
                with self.assertRaises(ValueError):
                    verify(dict(row, depth8On=not on),plan)
                if not on:
                    with self.assertRaises(ValueError):
                        verify(dict(row, depth8Loads=1),plan)

    def test_clock_bracket(self):
        from gpu_depth8 import steady_clock
        samples = [(1,660),(4,660),(7,710),(9,660)]
        self.assertEqual(steady_clock(samples,2,4),660)
        self.assertIsNone(steady_clock(samples,2,8))
        self.assertIsNone(steady_clock(samples,0,3))
        self.assertIsNone(steady_clock(samples,8,10))
        self.assertIsNone(steady_clock([(1,660),(800000000,660)],2,3))
        self.assertIsNone(steady_clock([(1,0),(4,0)],2,3))

    def test_clock_groups_do_not_reuse_controls(self):
        from gpu_depth8 import matched, summarize_pairs
        frames = [[dict(serial=i*3+j, frame=i, draws=42, issue=10*i, issueCpu=i,
                        ns=100-i, depth8On=int(i>=2), depth8Loads=int(i>=2))
                   for j in range(3)] for i in range(5)]
        pairs = list(matched(frames,[(-1,660),(60,660)],0,50))
        self.assertEqual(len(pairs),1)
        self.assertIn('GPU wins=1, active=1',summarize_pairs(pairs))
        self.assertEqual(list(matched(frames,[(-1,660),(11,660),(15,710),(60,710)],0,50)),[])

    def test_dock_counter_only_requires_activity_and_no_partial_samples(self):
        from gpu_depth8 import coverage
        self.assertIn('counters only',coverage([0,0], True, 20))
        for seen,dock,n in (([0,0],False,20),([0,0],True,0),([2,0],True,10)):
            with self.assertRaises(ValueError):
                coverage(seen,dock,n)

    def test_producer_independent_of_loader(self):
        from gpu_depth8 import producer_row
        row = dict(frame=20, depth8Plan=3, depth8On=1, depth8Loads=5,
                   zPlan=1, zOn=1, zWrites=8)
        self.assertEqual(producer_row(row,1)['depth8Loads'],8)
        self.assertEqual(row['depth8Loads'],5)
        for key in ('depth8Plan','zPlan','depth8On','zOn','zWrites'):
            with self.assertRaises(ValueError):
                producer_row(dict(row, **{key:-1}),1)
