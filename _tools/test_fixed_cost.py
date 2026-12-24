import unittest
from fixed_cost import verify, pairs, TIMERS
from test_gpu_merge import fixture


class FixedCost(unittest.TestCase):
    def test_timers(self):
        frames=fixture(False)
        for f in frames:
            for r in f:
                r.update(vectorMode=3,vectorDepth=r['zWrites'],vectorColor=r['rgba'])
        verify(frames,False)
        with self.assertRaises(ValueError):
            verify(frames,True)
        for f in frames:
            for r in f:
                r.update(dict.fromkeys(TIMERS,1))
        verify(frames,True)
        frames[0][0]['vectorColor']=0
        with self.assertRaises(ValueError):
            verify(frames,True)

    def test_matching(self):
        row=dict(offset=0,draws=(1,2,3),cluster='6-7',fast=3513.6,mhz=967)
        for delta in [dict(cluster='transition'),dict(fast=None),dict(mhz=1050)]:
            self.assertFalse(list(pairs([row],[dict(row,**delta)],False,True)))
        self.assertEqual(len(list(pairs([row,row],[row],False,True))),1)
        self.assertFalse(list(pairs([row],[dict(row,offset=101000000)],True,True)))
        self.assertFalse(list(pairs([row],[dict(row,draws=(1,15,3))],False,False)))
