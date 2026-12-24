import subprocess
import tempfile
import unittest
from pathlib import Path


class Response(unittest.TestCase):
    def test_trigger(self):
        source=r'''
#include "I-091-response.h"
#include <cassert>
int main() {
  harbour_response::Gate gate;
  auto slow=[&]{ return gate.observe(4,34000000,28000000); };
  assert(!slow());
  assert(!gate.observe(6,34000000,28000000));
  assert(!slow());
  assert(!gate.observe(2,46000000,31000000));
  assert(!slow());
  assert(!gate.observe(1,33500000,26999999));
  assert(!gate.observe(1,33500000,33700000));
  assert(!gate.observe(5,33500000,27000000));
  assert(slow());
  for (int i=0;i<31;++i) assert(!slow());
  assert(slow());
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'test'
            root=Path(__file__).resolve().parents[1]/'05-investigations'
            subprocess.run(['c++','-std=c++17','-I',str(root),
                            '-x','c++','-','-o',str(target)],input=source,text=True,check=True)
            subprocess.run([str(target)],check=True)

    def test_verified_journal(self):
        from response_cost import journal
        def line(data):
            return '100.1 103 401 E HarbourPlace: '+data+'\n'
        def events(mode):
            return ''.join(line(f'tick={n} mode={mode} core=0 wall=34500000 cpu=28000000') for n in (4,5))
        begin=line('begin=5 to=6 cost=1000')
        end=line('end=13 ok=1')
        for mode,finish in ((2,5),(3,13)):
            thread,ticks,moves=journal(events(mode)+begin+line(f'end={finish} ok=1'),mode)
            self.assertEqual(thread,('103','401'))
            self.assertEqual(list(moves),[5])
        self.assertIn(5,journal(events(4)+line('shadow=5'),4)[2])
        for bad in (begin,begin+line('end=13 ok=0'),begin+line('end=5 ok=1'),
                    line('failed=5'),line('shadow=5'),begin.replace('to=6','to=4')+end,
                    begin+end.replace('103 401','103 402')):
            with self.assertRaises(ValueError):
                journal(events(3)+bad,3)
        with self.assertRaises(ValueError):
            journal(events(3).replace('core=0','core=7')+begin+end,3)

    def test_missing_serial(self):
        from response_cost import timing
        frames=[[dict(serial=i,frame=i,issue=100*i,issueCpu=50*i,ns=5,draws=9)] for i in (1,2,4,5)]
        self.assertEqual([r['frame'] for r in timing(frames)],[2,5])

    def test_next_buffer_relative_to_previous_present(self):
        from response_cost import readiness
        gaps=[(1,60000000,33333334),(60000000,120000000,93333334),
              (120000000,180000000,None)]
        self.assertEqual(readiness(gaps),'ready_over_budget=1/2 unknown=1')
