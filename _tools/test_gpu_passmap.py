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

    def test_balanced_ranking(self):
        # Double phase zero with a slow, single-shader hit only there.
        extra = self.log.splitlines()[:2]
        log = self.log + "\n" + "\n".join(extra).replace("=0 ", "=40 ").replace(
            "def,1,2,6,921600,0,15000", "def,0,2,6,921600,0,400000")
        frames = self.frames + [[{}, {}, dict(frame=40,serial=40,draws=2200,ns=9000000)]]
        table = analyze(frames,log,rank=True).split("Segment 9 by rotation")[1]
        self.assertIn("0000000000000def 1 0.50 0.200", " ".join(table.split()))
        self.assertIn("mixed 8 7.50 0.113", " ".join(table.split()))
        self.assertNotIn("mixed-first-",table)
        with self.assertRaises(ValueError):
            analyze(frames, log, 8, rank=True)

    def test_late(self):
        log = self.log.replace("passmap=", "latepass=")
        for i in reversed(range(8)):
            log = log.replace(f" {i+8},9,def", f" {i+16},9,def")
            log = log.replace(f" {i},8,abc", f" {i},7,123,0,1,6,800,0,25000 {i+8},8,abc")
        self.assertIn("Segment 7 | estimated passes 0.200 ms", analyze(self.frames, log))
        with self.assertRaises(ValueError):
            analyze(self.frames, log.replace("0,7,123", "0,8,123"))
        with self.assertRaises(ValueError):
            analyze(self.frames, log, 8)

    def test_bad_coverage(self):
        for log in (self.log.replace("0,8,abc","1,8,abc"),
                    self.log.replace("8,9,def","8,8,def"),
                    self.log.replace("15000","1000001"),
                    self.log.rsplit(" ",1)[0],self.log+"\n"+self.log):
            with self.assertRaises(ValueError):
                analyze(self.frames,log)
