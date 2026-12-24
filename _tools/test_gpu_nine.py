import unittest
from gpu_nine import tags, paired, profile, verify_paths
from test_route_memory import path


class Nine(unittest.TestCase):
    def test_texture_at_tail(self):
        log = ('nine=8 0,0,0,1,4,10,20\n'
               'tail9=8 16,1,0,30\n'
               'tex9=8 0 5,5,7,320,240,6,2,1,0,0,0,128,3,121,1,1')
        span = [100,1,4,0,1,0]+[0]*8+[1,128]
        result = paired(*tags(log),dict(serial=8),0,span)
        self.assertIn(('tail','texture load',30), result)
        self.assertIn(('texture','320x240 f6 direct',30), result)
        with_other = log.replace('16,1,0,30', '17,2,0,30')
        span[4] = 2
        mixed = paired(*tags(with_other),dict(serial=8),0,span)
        self.assertTrue(any(k=='mixed' and '320x240 f6 direct with ' in label and ns==30
                            for k,label,ns in mixed))
        span[4] = 1
        for bad in (log.replace('16,1','8,1'), log.replace('0,30','0,99'),
                    log.replace('tail9','bad'),log.replace('8 0 5,','8 0 6,'),
                    log.replace('8 0 5,','8 1 5,'),log+'\nnine=8 duplicate'):
            with self.assertRaises(ValueError):
                paired(*tags(bad),dict(serial=8),0,span)

    def test_repeat_cost_counts_gap_once(self):
        token = '5,5,7,128,128,6,2,1,0,0,0,128,4,121,1,0'
        log = ('nine=8 0,0,0,1,4,10,20\n'
               'tail9=8 16,6,0,30\n'
               'tex9=8 0 ' + ' '.join([token]*6))
        span = [100,1,4,0,6,0]+[0]*8+[6,768]
        result = paired(*tags(log),dict(serial=8),0,span)
        self.assertEqual([ns for kind,_,ns in result if kind=='repeat-gap'], [30])

    def test_reloads_reset_by_level_and_segment(self):
        from gpu_nine import reloads
        from types import SimpleNamespace
        def load(generation, level=0, ordinal=1):
            return SimpleNamespace(obj=3,width=128,height=128,fmt=6,ordinal=ordinal,level=level,generation=generation,cause=3 if generation else 1)
        rows = [load(1),load(1,1),load(2,ordinal=2),load(2,ordinal=2),load(0,ordinal=3)]
        self.assertEqual(list(reloads(rows)), [
            ('covering resolve','changed generation','later gap','128x128 f6'),
            ('covering resolve','same generation','same gap','128x128 f6'),
            ('CPU','untracked','later gap','128x128 f6')])
        self.assertEqual(list(reloads(rows[:1])), [])

    def test_short_rotation(self):
        span = [100,1,2,0,0,0]+[0]*10
        self.assertEqual(paired({}, {}, dict(serial=8),3,span), [])
        tail = tags("tail9=8 0,0,0,20")
        self.assertEqual(paired(*tail,dict(serial=8),2,span), [('tail','no dispatch',20)])
        for p in (0,1,2):
            with self.assertRaises(ValueError):
                paired({}, {}, dict(serial=8),p,span)

    def test_phase_means(self):
        frames,markers=[],[]
        for n in range(5):
            frames.append([{}, {}, dict(frame=n*5,serial=n,draws=2400,ns=10_000_000)])
            parts=['0,0,0,0,0,0']*8+['10000000,4,4,4,0,0']
            markers.append(f'slices={n} '+ ' '.join(x+',0'*14 for x in parts))
            markers.append(f'nine={n} 0,0,0,1,4,500000,1500000')
            if n%4==0:
                markers.append(f'tail9={n} 0,0,0,1000000')
        data=tags('\n'.join(markers))
        lines=list(profile(frames,data))
        self.assertIn('gap 2.000 ms',lines)
        self.assertIn('pass 6.000 ms',lines)
        self.assertIn('tail 1.000 ms',lines)
        with self.assertRaises(ValueError):
            list(profile(frames[:3],data))

    def test_fixed_schedule(self):
        frames=path('base')
        for f in frames:
            for r in f:
                r.update(rgbaMode=1,rgba=3,depth8Plan=3,zPlan=3,depth8On=1,zOn=1,
                         depth8Loads=2,zWrites=5)
        verify_paths(frames,'combo')
        for name in ('base','rgba','depth'):
            with self.assertRaises(ValueError):
                verify_paths(frames,name)
        frames[1][1]['depth8On']=0
        with self.assertRaises(ValueError):
            verify_paths(frames,'combo')

    def test_clock_filter_requires_full_match_count(self):
        from gpu_nine import clock_filter
        rows = [dict(draws=(1,2,n*30),offset=n,mhz=1100,gpu=1000000) for n in range(30)]
        trial = [dict(r,gpu=800000) for r in rows]
        self.assertIn('median=-0.200', clock_filter(rows,trial,True))
        trial[0]['mhz']=1050
        self.assertIn('insufficient matches (29)',clock_filter(rows,trial,True))

    def test_zero_pass_slice_is_reported_separately(self):
        data=[]
        frames=[]
        for i in range(5):
            frames.append([{}, {}, dict(frame=i*5,serial=i,draws=2222,ns=100)])
            entries=['0,0,0,0,0,0']*8+['100,0,0,0,0,0' if i==4 else '100,4,4,4,0,0']
            data.append(f'slices={i} '+' '.join(s+',0'*14 for s in entries))
            if i!=4:
                data.append(f'nine={i} 0,0,0,1,4,1,2')
            if not i:
                data.append('tail9=0 0,0,0,2')
        summary=list(profile(frames,tags('\n'.join(data))))
        self.assertIn('excluded 1 samples',summary[0])
        self.assertIn('samples=4',summary[1])
