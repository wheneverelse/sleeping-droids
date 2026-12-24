import unittest
from gpu_display import records, window, comparable
from test_route_memory import path


def fixture():
    frames=path('base')
    for f in frames:
        for r in f:
            enabled=r['frame']//31%2
            r.update(privateBytes=0,rgbaMode=1,rgba=4,displayMode=enabled,displayLoads=0)
        f[-1]['displayLoads']=enabled
    return frames


class Display(unittest.TestCase):
    def test_verified_modes(self):
        frames=fixture()
        rows=list(records(frames,[]))
        self.assertTrue(rows)
        self.assertTrue(all(r['display']==r['block']%2 and r['frame']%5 and
                            r['frame']%31>=2 for r in rows))
        for field,value in [('displayMode',1),('displayLoads',1),('privateBytes',8),('rgbaMode',0)]:
            bad=fixture()
            bad[0][0][field]=value
            with self.assertRaises(ValueError):
                list(records(bad,[]))

    def test_screen_writes_keep_loader_fixed(self):
        frames=fixture()
        for f in frames:
            for r in f:
                r.update(screenMode=r['displayMode'],screenWrites=r['displayLoads'],
                         displayMode=1,displayLoads=0)
            f[-1]['displayLoads']=1
        rows=list(records(frames,[],screen=True))
        self.assertTrue(rows)
        self.assertTrue(all(r['display']==r['block']%2 for r in rows))
        for key,value in [('displayMode',0),('displayLoads',0),('screenMode',1),
                          ('screenWrites',1)]:
            row=frames[0][-1]
            old=row[key]
            row[key]=value
            with self.assertRaises(ValueError):
                list(records(frames,[],screen=True))
            row[key]=old

    def test_pass_matching_changes_pair_selection(self):
        a = dict(block=0,frame=10,mhz=1050,draws=(1,2,3),passes1=1,passes2=2,passes3=50)
        b = dict(a,block=1,frame=40,passes3=61)
        c = dict(b,frame=41,passes3=60,draws=(3,2,3))
        self.assertEqual(comparable([a,b,c],True,False)[0][1]['frame'],40)
        self.assertEqual(comparable([a,b,c],True,True)[0][1]['frame'],41)

    def test_matched_trials_require_activity(self):
        rows=[]
        for n in range(3,23):
            for block in range(4):
                mode=block%2
                rows.append(dict(frame=block*31+n,block=block,draws=(100,110,2000+n),
                    mhz=1050,display=mode,gpu=26-mode/4,cpu=22,interval=33,passes=100,passes1=10,passes2=30,passes3=60,
                    gpu1=1,gpu2=5,gpu3=20-mode/4))
        result=' '.join(window('dock',rows))
        self.assertIn('equal=True matchPasses=True pairs=40 wins=40',result)
        self.assertIn('gpu3=-0.250',result)
        rows[1]['display']=0
        with self.assertRaises(ValueError):
            list(window('dock',rows))
        with self.assertRaises(ValueError):
            list(window('dock',[dict(r,display=0) for r in rows]))

    def test_display_dispatch_mix(self):
        from screen_transfers import describe
        frames=[]
        lines=[]
        for mode in (0,1):
            r=dict(frame=mode*35,serial=mode,screenMode=mode,screenWrites=mode,
                   displayMode=1,displayLoads=1,draws=2200,ns=2000)
            frames.append([{}, {}, r])
            counters=[2000,2200,12,44,3-mode,0,1,1800+12600*mode,0,0,0,0,
                      1-mode,7200*(1-mode),0,0,0,0,1,7200]
            lines.append(f'slices={mode} '+','.join(map(str,counters)))
        log='\n'.join(lines)
        self.assertIn(' -> ', ' '.join(describe(frames,log)))
        with self.assertRaises(ValueError):
            list(describe(frames,lines[0]))
        with self.assertRaises(ValueError):
            list(describe(frames,log.replace('2200,12,44,3','2200,12,44,2')))
