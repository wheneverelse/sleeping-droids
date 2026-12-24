import unittest
from opening_focus import neighbours


class Neighbours(unittest.TestCase):
    def test_validate(self):
        r = dict(aCalls=4, aPages=5, aSingles=3, aSame=0, aForward=1,
                 aBackward=1, aOverlap=0, aNear=1, aRecent=3,
                 aProtect=900000, aTouchNs=500000)
        self.assertIn('0.5000 ms',list(neighbours([r,r]))[-1])
        self.assertEqual(list(neighbours([{}])),[])
        for bad in [dict(aRecent=1),dict(aOverlap=1),dict(aPages=4),
                    dict(aProtect=1),dict(aSingles=5)]:
            with self.assertRaises(ValueError):
                list(neighbours([dict(r,**bad)]))
        with self.assertRaises(ValueError):
            list(neighbours([r,{}]))

    def test_guard_schedule_and_activity(self):
        from opening_guard import verify_row
        for plan in (1,2,3,4):
            for frame in range(80):
                on = ((frame//20)+plan)%2==0
                width = (4 if plan<=2 else 2) if on else 0
                r = dict(frame=frame, guardWidth=width, guardPlan=plan,
                         guardEvents=1, guardExtra=int(on), aPages=2)
                verify_row(r,plan)
                for bad in (dict(guardPlan=0),dict(guardWidth=1),dict(guardExtra=3),
                            dict(guardEvents=-1)):
                    with self.assertRaises(ValueError):
                        verify_row(dict(r,**bad),plan)
                if not on:
                    with self.assertRaises(ValueError):
                        verify_row(dict(r, guardExtra=1),plan)

    def test_reverse_pairs_use_opposite_arms_and_same_phase(self):
        from opening_guard import crossover
        from opening_cost import SECOND
        def run(plan):
            frames=[]
            for n in range(50):
                on=n//20%2==plan%2
                t=(7 if n<20 else 27)*SECOND + n*100000
                frames.append([dict(frame=n,serial=n*3+i,guardPlan=plan,
                    guardWidth=4 if on else 0,guardEvents=2,guardExtra=int(on),
                    aCalls=4-int(on),aPages=6,draws=10,issue=t+i,issueCpu=t//2+i,
                    aProtect=10,rangeWall=100,ns=30,bytes=100) for i in range(3)])
            return frames,[(0,3*SECOND,0),(31*SECOND,32*SECOND,0)],''
        rows=list(crossover(run(1),run(2),1))
        counts=[r for r in rows if 'faster pairs' in r]
        self.assertEqual(len(counts),2)
        comparisons=[r for r in rows if 'across runs' in r]
        self.assertEqual(len(comparisons),2)
        for row in comparisons:
            self.assertIn('calls=-3.000',row)
        with self.assertRaises(ValueError):
            list(crossover(run(1),run(1),1))

    def test_long_blocks(self):
        from opening_guard import enabled, verify_row
        for plan in (1,2,3,4):
            expected=[False,True,True,False] if plan%2 else [True,False,False,True]
            self.assertEqual([enabled(i,plan,31) for i in range(8)],expected*2)
            for n in range(248):
                width=(4 if plan<=2 else 2) if expected[(n//31)%4] else 0
                verify_row(dict(frame=n,guardPlan=plan,guardWidth=width,guardSpan=31,
                                guardEvents=9,guardExtra=0,aPages=100),plan)
        with self.assertRaises(ValueError):
            enabled(2,1,18)
