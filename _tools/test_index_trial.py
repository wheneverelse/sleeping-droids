import unittest

from index_trial import match_draws, phases


def row(mode, count=0):
    return dict(indexMode=mode, direct=count, privateBytes=count*16, breaks=0)


class IndexTests(unittest.TestCase):
    def test_match_all_slots_without_reuse(self):
        a = [dict(draws=n) for n in (100, 200, 300)]
        b = [dict(draws=n) for n in (100, 211, 300)]
        c = [dict(draws=n) for n in (100, 190, 300)]
        self.assertEqual(list(match_draws([a, a], [b, c])), [(a, c)])

    def test_isolates_switch(self):
        frames = [[row(0)], [row(0), row(1)], [row(1, 2)], [row(0)], [row(1, 1)]]
        groups = phases(frames)
        self.assertEqual(groups, [[frames[i]] for i in (0, 2, 3, 4)])

    def test_rejects_bad_switch_or_unexercised_path(self):
        for modes in ((0, 1, 0), (0, 1, 0, 1)):
            with self.assertRaises(ValueError):
                phases([[row(mode)] for mode in modes])

    def test_bad_bytes_or_disabled_copy(self):
        for bad in (row(0, 1), dict(row(1, 1), privateBytes=16386),
                    dict(row(1, 1), privateBytes=1), {}):
            with self.assertRaises(ValueError):
                phases([[row(0)], [row(1, 2)], [row(0)], [row(1), bad]])
