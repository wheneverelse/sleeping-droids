import unittest
from gpu_seven import entries, samples, rank


class Seven(unittest.TestCase):
    def test_records(self):
        data, chunks = samples('seven=3 A\nrank7=3 0 a b\nrank9=3 0 c\nnine=3 B')
        self.assertEqual(data, {('seven',3):'A'})
        self.assertEqual(chunks[3], ['a','b'])
        for bad in ['seven=3 A\nseven=3 B', 'rank7=3 1 a']:
            with self.assertRaises(ValueError):
                samples(bad)

    def test_internal_and_guest(self):
        span = (600,2,5,0,1,1)
        raw = '1,1,0,1,8,20,200 0,0,1,1,4,30,100'
        info = ['0,0,0,0,0,0','ab,0,0,1,100,3']
        rows = list(entries(raw,info,0,span))
        self.assertEqual(rows[1], ('pass','gamma',200))
        self.assertEqual(rows[3], ('pass','guest pixel',100))
        self.assertEqual(rows[4], ('guest','00000000000000ab',100))
        for damaged in [info[:1],info[::-1]]:
            with self.assertRaises(ValueError):
                list(entries(raw,damaged,0,span))
        with self.assertRaises(ValueError):
            list(entries(raw.replace('200','500'),info,0,span))

    def test_phase_weight(self):
        frames, data, chunks = [], {}, {}
        for i in range(13):
            row = dict(frame=5*i, serial=i, draws=2200, ns=1000000)
            frames.append([{}, {}, row])
            data['slices',i] = ' '.join(['0,0,0,0,0,0']*6+['1000000,4,4,0,0,0']*3)
            data['seven',i] = '0,0,0,1,4,50000,100000'
            chunks[i] = ['ab,0,0,1,100,3']
        output = list(rank('dock',frames,data,chunks))
        self.assertIn('gap estimate=0.200 ms',output)
        self.assertIn('pass estimate=0.400 ms',output)
        self.assertIn('guest estimate=0.400 ms',output)
        self.assertIn('insufficient rotations',list(rank('dock',frames[:9],data,chunks)))

    def test_profile_preserves_boundary_changes(self):
        from gpu_seven import profiles
        data, frames = {}, []
        for i in range(2):
            row = dict(frame=i*5, serial=i, draws=2200, ns=100)
            frames.append([{}, {}, row])
            zero = ','.join(['0']*20)
            end = '100,0,0,0,1,0,1,123,'+','.join(['0']*12)
            data['slices',i] = ' '.join([zero]*(5+i)+[end]*(4-i))
        buckets = profiles(frames, data)
        self.assertEqual(len(buckets), 2)
        self.assertEqual({sum(key) for key in buckets}, {123})

    def test_audited_gap(self):
        from gpu_seven import verified_window
        log = '\n'.join(f'serial={i} frame={i//3} close={int(i%3==2)} issue={i*10000000} '
                        'ns=10 draws=2 passes=1 small=0 large=1'
                        for i in range(21) if i not in (10,11,12))
        frames = verified_window(log,0,10**9,(10,12))
        self.assertEqual([f[0]['frame'] for f in frames],[1,2,5,6])
        for gap in [None,(10,11),(10,13)]:
            with self.assertRaises(ValueError):
                verified_window(log,0,10**9,gap)
