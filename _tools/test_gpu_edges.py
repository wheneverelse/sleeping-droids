import unittest
from gpu_edges import analyze, decode, tags


class Edges(unittest.TestCase):
    def setUp(self):
        self.spans=[(500000,256,1,3,0,0)+(0,)*14,(1000000,2000,17,3,0,1)+(0,)*14]
        self.token='2,49,0,1,abc,0,10000,40000'

    def test_bounds(self):
        def read(token):
            return list(decode(dict(ns=1000000),0,self.spans,[token]))
        self.assertEqual(read(self.token),[(2,'same','upload','0000000000000abc',10000,40000)])
        for token in ('1,49,0,1,abc,0,1,2','2,49,1,1,abc,0,1,2','2,49,0,1,abc,1,1,2',
                      '2,49,0,1,abc,0,1,1000000','2,64,0,1,abc,0,1,2'):
            with self.assertRaises(ValueError):
                read(token)
        with self.assertRaises(ValueError):
            list(decode(dict(ns=1000000),0,self.spans,[]))

    def test_journal(self):
        for text in ('edges=1 1 x','edges=1 0 x\nedges=1 0 x','slices=1 1\nslices=1 2'):
            with self.assertRaises(ValueError):
                tags(text)

    def test_balanced_estimate(self):
        frames=[]
        log=[]
        spans=' '.join(','.join(map(str,s)) for s in self.spans)
        for i in range(81):
            frames.append([dict(serial=i*3+j,frame=i,ns=1000000,draws=2000) for j in range(3)])
            if i%5:
                continue
            for r in frames[-1][1:]:
                serial=r['serial']
                log.extend([f'slices={serial} {spans}',f'edges={serial} 0 {self.token}'])
        text='\n'.join(log)
        output=' '.join(' '.join(analyze(frames,text)).split())
        self.assertIn('32.00 0.320 1.280 53.33% same upload',output)
        with self.assertRaises(ValueError):
            list(analyze(frames[:75],text))


class LateUploadGroups(unittest.TestCase):
    def test_filter_mixed_and_private(self):
        from gpu_edges import late_uploads
        frames = []
        lines = []
        for i, (mode, mixed) in enumerate([(0, 0), (0, 1), (1, 0)]):
            frames.append([dict(indexMode=mode, frame=i*80, serial=i*3+j,
                                draws=2100, ns=900) for j in range(3)])
            s = i*3+2
            spans = [(100*j, 256*j, 1+int(j==9), 0, 0, 0)+(0,)*14 for j in range(1,10)]
            lines.append(f'slices={s} '+' '.join(','.join(map(str,x)) for x in spans))
            lines.append(f'edges={s} 0 9,49,0,2,d4e639c5162d3ffd,{mixed},10,20')
        report = list(late_uploads(frames, '\n'.join(lines)))
        self.assertIn('frames=2', report[0])
        self.assertIn('observations=1 same target upload only=1', report[2])
