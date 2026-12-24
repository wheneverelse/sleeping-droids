import unittest

from opening_focus import adjacent, aliases, check_ahead, check_resident, split


class OpeningFocus(unittest.TestCase):
    def test_inclusive_times(self):
        r = split(dict(rangeWall=100, lockWall=45, uploadWall=40, validWall=30, watchWall=37))
        self.assertEqual((r['rangeOther'],r['uploadOther'],r['watchAll']), (15,10,37))
        self.assertEqual(sum(r[k] for k in ('lock','rangeOther','validatePages','uploadOther')),100)

    def test_invalid_breakdown(self):
        for k,v in [('lockWall',61), ('validWall',41), ('watchWall',-1)]:
            row = dict(rangeWall=100, lockWall=45, uploadWall=40, validWall=30, watchWall=37)
            row[k] = v
            with self.assertRaises(ValueError):
                split(row)

    def test_skip_holes(self):
        frames = [[dict(serial=s, frame=f)] for s,f in [(1,1),(2,2),(4,3),(5,5),(6,6)]]
        self.assertEqual(list(adjacent(frames)), [(frames[0], frames[1]), (frames[3], frames[4])])

    def test_alias_totals(self):
        self.assertEqual(list(aliases([dict(watchWall=5)])), [])
        row = {h+k: 1 for h in 'ace' for k in ('Visits','Calls','Lock','Protect')}
        self.assertIn('lock=30.00% protect=30.00%', list(aliases([dict(row, watchWall=10, lockWall=1)]))[-1])
        for bad in [dict(row, watchWall=5), dict(aLock=1, watchWall=10),
                    dict.fromkeys([*row, 'watchWall'], 0)]:
            with self.assertRaises(ValueError):
                list(aliases([bad]))

    def test_require_read_ahead_activity(self):
        check_ahead([[{}]], 0)
        check_ahead([[dict(aheadMode=2, expanded=1, extra=36863)]], 2)
        for mode, extra in [(1, 0), (2, 36864), (3, 4096)]:
            with self.assertRaises(ValueError):
                check_ahead([[dict(aheadMode=mode, expanded=int(extra>0), extra=extra)]],mode)

    def test_require_residency_evidence(self):
        r = dict(residentMode=1, singleCalls=100, hits=80, changed=1, mismatch=0)
        self.assertEqual(check_resident([[r]], 1), (80, 1))
        for bad in [dict(hits=101),dict(changed=81),dict(mismatch=1),dict(residentMode=0)]:
            with self.assertRaises(ValueError):
                check_resident([[dict(r, **bad)]], 1)
        with self.assertRaises(ValueError):
            check_resident([[dict(r, residentMode=2)]], 2)
