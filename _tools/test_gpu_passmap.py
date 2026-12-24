import unittest
from gpu_passmap import analyze


class PassMapTest(unittest.TestCase):
    def setUp(self):
        self.frames = [[{}, {}, dict(frame=n,serial=n,draws=2200,ns=9000000)]
                       for n in range(40)]
        spans = " ".join(f"{i*1000000},{i*256},{i*8},100,1,1" for i in range(1,10))
        self.log = "\n".join(f"slices={i*5} {spans}\npassmap={i*5} "
                            f"{i},8,abc,0,1,3,921600,1,100000 "
                            f"{i+8},9,def,1,2,6,921600,0,15000" for i in range(8))

    def test_by_shader(self):
        result = analyze(self.frames,self.log)
        self.assertIn("estimated passes 0.800 ms", result)
        self.assertIn("0000000000000abc",result)
        self.assertIn("mixed",result)
        self.assertIn("mixed-first-0000000000000def",result)
        self.assertIn("Segment 9 is partial",analyze(self.frames,self.log,8))
        with self.assertRaises(ValueError):
            analyze(self.frames,self.log,7)

    def test_bad_coverage(self):
        for log in (self.log.replace("0,8,abc","1,8,abc"),
                    self.log.replace("8,9,def","8,8,def"),
                    self.log.replace("15000","1000001"),
                    self.log.rsplit(" ",1)[0],self.log+"\n"+self.log):
            with self.assertRaises(ValueError):
                analyze(self.frames,log)
