import unittest
from gpu_combined import classify, pairs, compare
from test_route_memory import path


def route():
    frames=path('base')
    for f in frames:
        for r in f:
            index=r['frame']//31%2
            colour=r['frame']//62%2
            r.update(indexMode=index,privateBytes=128*index,direct=index,
                     readyCandidates=5,readyDraws=index,readyKept=index,
                     rgbaMode=colour,rgba=16*colour)
    return frames


class Combined(unittest.TestCase):
    def test_paths_and_transition_exclusion(self):
        frames=route()
        modes=classify(frames)
        self.assertNotIn(62,modes)
        self.assertNotIn(63,modes)
        self.assertEqual(modes[64],('colour',48))
        self.assertEqual(modes[95],('both',48))
        self.assertEqual(modes[38],('index',0))
        with self.assertRaises(ValueError):
            classify(frames[:90])
        for field,value in [('indexMode',0),('rgbaMode',1),('readyKept',2)]:
            broken=route()
            broken[38][2][field]=value
            with self.assertRaises(ValueError):
                classify(broken)

    def test_pair_limits(self):
        a=dict(frame=1,end=0,draws=(1,2,3),mhz=1050)
        b=dict(a,frame=2,end=2300000000,draws=(11,2,3))
        rows={'base':[a,dict(a,frame=3)],'both':[b]}
        self.assertEqual(len(list(pairs(rows,'base','both',True))),1)
        self.assertIn('insufficient',compare(rows,'base','both',True))
        b['mhz']=1100
        self.assertFalse(list(pairs(rows,'base','both',True)))
        self.assertTrue(list(pairs(rows,'base','both',False)))
        b['end']+=1
        self.assertFalse(list(pairs(rows,'base','both',False)))
        b.update(end=0,draws=(12,2,3))
        self.assertFalse(list(pairs(rows,'base','both',False)))

    def test_direction_and_medians(self):
        group=[dict(frame=n*2,end=n*4_000_000_000,draws=(1,2,3),mhz=1050,
                    gpu=26,gpu2=6,gpu3=19,cpu=24,interval=33,passes=1000)
               for n in range(30)]
        trial=[dict(r,frame=r['frame']+1,gpu=25.5) for r in group]
        result=compare({'base':group,'colour':trial},'base','colour',True)
        self.assertIn('wins=30',result)
        self.assertIn('gpu=-0.500',result)
        self.assertIn('30/-0.500 none',result)
