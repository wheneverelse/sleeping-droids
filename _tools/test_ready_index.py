from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class ReadyIndex(unittest.TestCase):
    @unittest.skipUnless(shutil.which("c++"), "needs C++17")
    def test_masks(self):
        source = r"""
#include "I-065-ready.h"
#include <cassert>
int main() {
    using harbour_ready::eligible;
    uint32_t fetch[3]{};
    assert(!eligible(false,false,fetch,0,0));
    assert(!eligible(true,true,fetch,~0ULL,~0ULL));
    assert(eligible(true,false,fetch,0,0));
    for (int n=0; n<96; ++n) {
        uint32_t one[3]{};
        one[n/32]=uint32_t(1)<<(n%32);
        uint64_t bit=uint64_t(1)<<(n%64);
        assert(eligible(true,false,one,n<64?bit:0,n<64?0:bit));
        assert(!eligible(true,false,one,n<64?~bit:~0ULL,n<64?~0ULL:~bit));
    }
    fetch[0]=1;
    fetch[1]=2;
    fetch[2]=4;
    assert(!eligible(true,false,fetch,1,4));
    assert(eligible(true,false,fetch,1|(2ULL<<32),4));
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp)/"ready"
            inc = Path(__file__).resolve().parents[1]/"05-investigations"
            subprocess.run(["c++","-std=c++17","-I",inc,"-x","c++","-","-o",exe],
                           text=True,input=source,check=True)
            subprocess.run([exe],check=True)

    def test_telemetry(self):
        from gpu_hotindex import validate_ready
        row=dict(readyCandidates=5,direct=4,readyDraws=3,readyKept=2)
        validate_ready(row)
        validate_ready(dict.fromkeys(row,0))
        for change in (dict(readyCandidates=3),dict(readyKept=4),dict(readyDraws=5),
                       dict(readyKept=-1),dict(direct=0)):
            with self.assertRaises(ValueError):
                validate_ready(dict(row,**change))
        del row['readyKept']
        with self.assertRaises(ValueError):
            validate_ready(row)

    def test_local_retention_does_not_imply_frame_savings(self):
        from gpu_hotindex import summarize
        rows=[]
        for n in range(30):
            for mode in range(2):
                rows.append(dict(frame=n+31*mode,block=mode,draws=(110,200,2100+n),
                    readyCandidates=5,readyDraws=mode,readyKept=mode,mhz=1050,
                    direct=mode,privateBytes=128*mode,passes=12+mode,uploads=16,
                    breaks=0,bytes=4,gpu=26+mode,cpu=22,interval=33,
                    gpu1=1,gpu2=5,gpu3=20+mode,passes1=1,passes2=4,passes3=7+mode))
        text=' '.join(summarize('dock',rows))
        self.assertIn('pass retained through draw 100.00%',text)
        self.assertIn('fewer passes=0 fewer passes and less GPU time=0',text)
        self.assertIn('mean GPU delta ms=+1.000',text)
