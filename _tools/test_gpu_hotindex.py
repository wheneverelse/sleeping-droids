import unittest

from gpu_hotindex import records, match, summarize
from test_route_memory import path


class TargetedIndices(unittest.TestCase):
    def test_only_adjacent_blocks_and_similar_draw_counts(self):
        rows = [dict(frame=i*31+3, block=i, draws=(100,200,300), mhz=1050) for i in range(4)]
        self.assertEqual(len(list(match(rows))),2)
        self.assertFalse(list(match([rows[0],rows[3]])))
        self.assertEqual(len(list(match(rows[:3]))),1)
        rows[1]['draws']=(111,200,300)
        self.assertFalse(list(match(rows[:2])))
        rows[1]['draws']=(110,200,300)
        rows[1]['mhz']=1100
        self.assertEqual(len(list(match(rows[:2]))),1)
        self.assertFalse(list(match(rows[:2],True)))

    def test_schedule_and_transition_guard(self):
        frames=path('base')
        for f in frames:
            for row in f:
                mode=row['frame']//31%2
                row.update(indexMode=mode,direct=mode,privateBytes=mode*128)
        rows=list(records(frames,[]))
        self.assertTrue(rows)
        self.assertTrue(all(r['frame']%31>=2 and r['frame']%5 for r in rows))
        self.assertIn('insufficient matches',' '.join(summarize('short',rows)))
        frames[31][2]['indexMode']=0
        with self.assertRaises(ValueError):
            list(records(frames,[]))

    def test_both_directions_and_slot_totals(self):
        rows=[]
        for n in range(3,23):
            for block in range(4):
                mode=block%2
                rows.append(dict(frame=block*31+n,block=block,draws=(100,110,2000+n),
                    mhz=1050, direct=mode, privateBytes=128*mode, passes=12,
                    uploads=16,breaks=0,bytes=4,gpu=26-mode,cpu=22,interval=33,
                    gpu1=1,gpu2=5,gpu3=20-mode,passes1=1,passes2=4,passes3=7))
        lines=' '.join(summarize('dock',rows))
        self.assertIn('equal=True pairs=40 GPU wins=40',lines)
        self.assertIn('gpu3=-1.000',lines)
        self.assertIn('median GPU -1.000 ms',lines)
