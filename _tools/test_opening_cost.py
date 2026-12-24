import unittest

from opening_cost import phases, SECOND


class OpeningCost(unittest.TestCase):
    def test_alignment(self):
        delay, windows = phases([(0,3*SECOND,0),(31*SECOND,32*SECOND,0)])
        self.assertEqual(delay,3)
        self.assertEqual(windows[0][1:],(6*SECOND,19*SECOND))
        self.assertEqual(windows[1][1:],(26*SECOND,31*SECOND))

    def test_ambiguous_gap_or_early_end(self):
        for gaps in ([],[(0,2*SECOND,0)],[(0,2*SECOND,0),(3*SECOND,5*SECOND,0)]):
            with self.assertRaises(ValueError):
                phases(gaps)

    def test_cluster_sample_counts(self):
        from opening_cost import cluster_summary
        samples = [(1,660,'0-5',0),(2,710,'0-7',1017600),(3,710,'0-7',3513600)]
        self.assertEqual(cluster_summary(samples),'onlineSamples=0-5x1,0-7x2 policy6PeakMHz=3513.6')
