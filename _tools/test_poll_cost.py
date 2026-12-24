import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from poll_cost import samples


class PollCost(unittest.TestCase):
    def test_lock_and_sleep_paths(self):
        source = r'''
#include <cassert>
#include "I-057-wait.h"
#include "I-087-poll.h"
struct Lock {
  int success, attempts=0, blocks=0;
  bool try_lock() { return ++attempts==success; }
  void lock() { ++blocks; }
};
int main() {
  using namespace harbour_wait;
  for(unsigned mode=0;mode<=4;++mode) {
    assert(sleep_us(1,false,mode)==1000);
    assert(sleep_us(5,true,mode)==5000);
    assert(sleep_us(1,true,mode)==(mode==2?250:(mode==1||mode==4)?500:1000));
    for(int success : {1,2,13,14}) {
      pending={};
      Lock l{success};
      acquire(l,mode);
      assert(l.attempts==(mode<3?0:mode==3?1:success>13?13:success));
      assert(l.blocks==(mode<3 || (mode==3 && success>1) || success>13));
      assert(pending.contended==(mode>=3 && success>1));
      assert(pending.recovered==(mode==4 && success>1 && success<=13));
    }
  }
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            (d/'sys').mkdir()
            (d/'sys/system_properties.h').write_text(
                '#include <initializer_list>\n#define PROP_VALUE_MAX 92\n'
                'inline int __system_property_get(const char*,char*){return 0;}\n')
            root=Path(__file__).resolve().parents[1]/'05-investigations'
            subprocess.run(['c++','-std=c++17','-I',str(d),'-I',str(root),
                            '-x','c++','-','-o',str(d/'test')],input=source,text=True,check=True)
            subprocess.run([str(d/'test')],check=True)

    @patch('poll_cost.verify')
    def test_invalid_counts(self,verify):
        frames=[[dict(serial=i*3+j,draws=2100,ringNs=0,ringCpu=0,regNs=0,regCpu=0,
                      fenceNs=0,fenceCpu=0,schedOk=1,queuedNs=0,pollMode=3,sleeps=1,
                      sleepUs=1000,misses=1,contended=1,recovered=0,lockNs=0,
                      issue=i*3000+j*1000,issueCpu=0,ns=1,memWait=1,regWait=0)
                 for j in range(3)] for i in range(2)]
        self.assertEqual(len(list(samples(frames,3))),1)
        for bad in (dict(recovered=1),dict(sleeps=2),dict(pollMode=4),dict(schedOk=0)):
            with self.assertRaises(ValueError):
                list(samples([frames[0],[dict(r,**bad) for r in frames[1]]],3))
