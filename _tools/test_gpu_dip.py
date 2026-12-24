import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from gpu_dip import SECOND, timeline, core_windows
from gpu_merge import records
from test_gpu_merge import fixture


class ClockDip(unittest.TestCase):
    def test_control_requires_off(self):
        frames = fixture(False)
        with self.assertRaises(ValueError):
            list(records(frames, [], control=True))
        for f in frames:
            for r in f:
                r['mergeMode'] = 0
        rows = list(records(frames, [], control=True))
        self.assertTrue(rows)
        self.assertFalse(any(r['merged'] for r in rows))
        frames[34][0]['merged'] = 1
        with self.assertRaises(ValueError):
            list(records(frames, [], control=True))

    def test_bin_edges(self):
        stamps = [i*SECOND/4 for i in range(24)]
        clocks = [(t, 900) for t in stamps]
        gaps = [(t, t+50e6+(i==2)) for i,t in enumerate(stamps)]
        gaps.append((6*SECOND,6*SECOND+30e6))
        frames = [dict(start=t,draws=(1,2,3),passes=4,merged=0,gpu=25,
                       gpu3=20,cpu=22,interval=33) for t in stamps]
        def run(samples):
            return list(timeline(gaps,samples,frames,SECOND,5*SECOND))
        bins = run(clocks)
        self.assertEqual(len(bins),12)
        self.assertEqual([b['slow'] for b in bins], [0,1]+[0]*10)
        self.assertEqual(bins[1]['draws'],6)
        for bad in [clocks[2:],clocks[::-1],[(0,0)]+clocks[1:]]:
            with self.assertRaises(ValueError):
                run(bad)

    def test_idle_vs_missing(self):
        with TemporaryDirectory() as d:
            folder=Path(d)
            (folder/'clock.txt').write_text('3 0-7 2400000 1017600 832000000\n')
            def run(total):
                (folder/'load.txt').write_text(''.join(
                    f't {t}\n'+''.join(f'cpu{i} 0 0 0 {v} 0 0 0 0\n' for i in range(8))
                    for t,v in [(3,0),(3.5,total)]))
                return list(core_windows(folder,[(SECOND,832)],SECOND,5*SECOND))
            self.assertIn('busy_6=0.0% busy_7=0.0%',run(50)[0])
            gaps = [(SECOND, SECOND+60e6), (SECOND*1.5, SECOND*1.6)]
            idle = list(core_windows(folder,[(SECOND,832)],SECOND,5*SECOND,gaps))
            self.assertIn('over50=1',idle[0])
            with self.assertRaises(ValueError):
                run(0)

    def test_stall_context_reports_both_modes_at_transition(self):
        from gpu_dip import stall_context
        with TemporaryDirectory() as d:
            folder = Path(d)
            (folder/'clock.txt').write_text('9 0-7 2400000 1017600 832000000\n')
            (folder/'command.txt').write_text('9.1 2 120\n9.9 7 180\n')
            frames = [[dict(issue=SECOND-10,vectorMode=0)],
                      [dict(issue=SECOND+10,vectorMode=3)]]
            gaps = [(SECOND-50e6, SECOND),(SECOND, SECOND+50e6+1)]
            result = list(stall_context(folder,gaps,[(SECOND,832)],frames))
            self.assertEqual(len(result),1)
            self.assertIn('last_CPUs=[2]',result[0])
            self.assertIn('nearby_vector_modes=[0, 3]',result[0])
