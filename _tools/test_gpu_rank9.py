import unittest

from gpu_rank9 import classify, estimate, opening_prefix, metadata, observations, rank


class RankNine(unittest.TestCase):
    def test_opening_cutoff_does_not_halve_short_capture(self):
        lines = [f'serial={i} frame={i} close=1 issue={7000+t*10**9}'
                 for i, t in enumerate((0, 1, 2, 17, 30, 31, 60))]
        short = '\n'.join(lines[:5])
        self.assertEqual(opening_prefix('\n'.join(lines)), short)
        self.assertEqual(opening_prefix(short), short)

    def test_groups(self):
        self.assertEqual(classify('ab,0,0,3,128,4', 3, 4), ('00000000000000ab', 3, 128, 4))
        self.assertEqual(classify('ab,cd,0,3,128,4', 3, 4), classify('cd,ab,0,3,128,4', 3, 4))
        self.assertEqual(classify('ab,cd,1,3,128,4', 3, 4)[0], 'unresolved mix')
        self.assertEqual(classify('ab,0,0,2,128,4', 3, 6)[0], 'mixed families')
        self.assertIsNone(classify('0,0,0,0,0,0', 1, 2))

    def test_reject_inconsistent_groups(self):
        for token in ('a,a,0,2,0,1', '0,b,0,2,0,0', 'a,0,0,0,0,0',
                      'a,0,0,3,2,1', 'a,0,0,2,-1,1', 'a,0,0,1,20,3'):
            with self.subTest(token=token), self.assertRaises(ValueError):
                classify(token, 2, 4)

    def test_chunk_continuity(self):
        self.assertEqual(metadata('rank9=1 0 a b\nrank9=1 2 c')[1], ['a', 'b', 'c'])
        for text in ('rank9=1 1 a', 'rank9=1 0 a\nrank9=1 0 b'):
            with self.assertRaises(ValueError):
                metadata(text)

    def test_bound_to_actual_pass(self):
        span = (200, 2, 1, 0, 0, 0)
        raw = '0,0,0,2,4,30,140'
        info = ['a,0,0,2,999,30']
        self.assertEqual(list(observations(raw, info, 0, span))[0][-1], 140)
        for bad, tokens in [(raw, []), (raw, info*2), (raw.replace('140', '180'), info)]:
            with self.assertRaises(ValueError):
                list(observations(bad, tokens, 0, span))
        self.assertEqual(list(observations('', [], 1, span)), [])

    def test_estimate_and_coverage(self):
        rows = [(0, 1, 1, 1, 1000000), (1, 1, 1, 1, 1000000)]
        self.assertEqual(estimate(rows, {0: 4, 1: 2, 2: 3, 3: 4}), 0.75)
        self.assertIn('insufficient rotations', list(rank('dock', [], {}, {})))
