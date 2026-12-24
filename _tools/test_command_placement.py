import subprocess
import tempfile
import unittest
from pathlib import Path


class PlacementTrigger(unittest.TestCase):
    def test_requires_sustained_cpu_and_slow_core(self):
        source = r'''
#include "I-086-placement.h"
#include <cassert>
int main() {
  harbour_placement::Trigger t;
  auto slow = [&] { return t.observe(2,38000000,31000000); };
  assert(!slow());
  assert(!t.observe(6,38000000,31000000));
  assert(!slow());
  assert(!t.observe(1,34000000,31000000));
  assert(!slow());
  assert(!t.observe(2,38000000,27000000));
  assert(!slow());
  assert(!t.observe(2,110000000,31000000));
  assert(!slow());
  assert(!t.observe(-1,38000000,31000000));
  assert(!slow());
  assert(slow());
  for(int i=0;i<30;++i) assert(!slow());
  assert(!slow());
  assert(slow());
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)/'trigger'
            root = Path(__file__).resolve().parents[1]
            subprocess.run(['c++','-std=c++17','-I',str(root/'05-investigations'),
                            '-x','c++','-','-o',str(target)],input=source,text=True,check=True)
            subprocess.run([str(target)],check=True)


class RecoveryAudit(unittest.TestCase):
    def test_restoration_and_cooldown(self):
        from placement_recovery import journal
        sample = '100.1 22 25 E HarbourPlace: sample=120 core=4\n'
        move = '100.2 22 25 E HarbourPlace: move=121 from=4 to=7 restore=0 cost=61000\n'
        self.assertEqual(list(journal(sample+move)[1]), [121])
        for bad in (move.replace('restore=0','restore=-1'),move.replace('to=7','to=1'),
                    move.replace('22 25','22 26'),move+move.replace('121','152')):
            with self.assertRaises(ValueError):
                journal(sample+bad)

    def test_excludes_partial_frames_and_gaps(self):
        from placement_recovery import recovery
        frames = [[dict(frame=i,serial=i*3+j,issue=i*32000000,issueCpu=i*23000000)
                   for j in range(3)] for i in range(11)]
        def read():
            return next(recovery(frames,{0:dict(cost=100)}))
        self.assertIn('CPU=23.00 issue=32.00 ms over35=0',read())
        frames[4][0]['serial'] += 1
        self.assertIn('incomplete',read())
        frames.pop()
        self.assertIn('incomplete',read())

    def test_off_cpu_only_contiguous_heavy_frames(self):
        from placement_recovery import off_cpu
        frames = [[dict(serial=i*3+j,issue=(i*3+j)*3000000,
                        issueCpu=(i*3+j)*2000000,draws=2000)
                   for j in range(3)] for i in range(2)]
        self.assertIn('3.000 1.000 1.000 1.000',off_cpu(frames))
        frames[1][2]['draws'] = 1999
        self.assertEqual('no heavy frames',off_cpu(frames))
