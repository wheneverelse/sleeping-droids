import unittest

from gpu_eight import analyze, break_counts, decode


class SegmentEight(unittest.TestCase):
    def test_mixed(self):
        self.assertEqual(list(decode('9,2,1,3,36,30,40', 0, (90,3,4,0,2,1))), [
            ('gap','resolve copy + EDRAM dump + buffer copy',30),
            ('pass','guest pixel + color to color',40)])

    def test_reject_incomplete_and_inconsistent(self):
        for data in ('', '0,0,0,1,3,1,2', '128,1,0,0,0,1,1', '0,0,0,0,0,5,6',
                     '0,0,1,0,0,1,1', '0,0,0,0,0,0,0 0,0,0,0,0,0,0'):
            with self.assertRaises(ValueError):
                list(decode(data, 0, (10,2,4,0,2,0)))

    def test_equal_phase_weight(self):
        frames, log = [], []
        for i in range(5):
            row = dict(serial=i, draws=2048, frame=i*5, ns=10000000)
            frames.append([{}, {}, row])
            tokens = ['0,0,0,0,0,0']*7 + ['10000000,2,4,0,0,0']*2
            log.append(f"slices={i} " + ' '.join(tokens))
            log.append(f"eight={i} 0,0,0,1,32,0,{1000000 if i%4 else 2000000}")
        report = analyze(frames, '\n'.join(log))
        self.assertIn('pass estimate 5.000 ms', report)
        with self.assertRaises(ValueError):
            analyze(frames[:3], '\n'.join(log))

    def test_break_counts(self):
        def row(n):
            return f' {n} {n} {n} 0 0 0 {n} {n} 0'
        good = '2' + row(4) + row(2) + row(1)
        self.assertEqual(break_counts(good, 4)[0], 2)
        for data in ('', good + ' 1', '3'+row(4)+row(2)+row(1),
                     '2'+row(4)+row(2)+row(2), '1'+row(4)+row(1)+row(1)):
            with self.assertRaises(ValueError):
                break_counts(data, 4)
