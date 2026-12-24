import unittest

from gpu_gaps import analyze, parse


class SegmentGaps(unittest.TestCase):
    def setUp(self):
        self.span = (1000000, 250, 4, 88, 3, 1)
        self.data = "0,9,2,128,0,0,4,0,100000 4,16,1,44,1,1,5,0,250000"

    def test_includes_final_tail(self):
        a,b = parse(self.data, self.span, 0)
        self.assertEqual(a[0], "resolve copy + EDRAM dump")
        self.assertEqual(b[0], "texture load + buffer + image")
        self.assertFalse(a[-1])
        self.assertTrue(b[-1])

    def test_barriers_distinct(self):
        row = parse("1,0,0,0,0,0,2,0,555", self.span, 1)
        self.assertEqual(row[0][0], "barrier only")

    def test_rejects_malformed_or_partial(self):
        for bad in (self.data.split()[0], self.data.replace("4,16", "3,16"),
                    self.data.replace("250000", "950000"), self.data.replace("9,2", "9,1"),
                    self.data.replace("9,2", "128,2"), self.data.replace("44,1", "44,2"),
                    self.data.replace("44,1", "44,-1")):
            with self.assertRaises(ValueError):
                parse(bad, self.span, 0)

    def test_uneven_rotation(self):
        frames = [[dict(indexMode=0,direct=0)]*2 +
                   [dict(indexMode=0,direct=0,frame=n,serial=n,draws=2222,ns=9000000)]
                  for n in range(21)]
        spans = " ".join(f"{i*1000000},{i*256},{i*4},100,{i*3},{i}" for i in range(1,10))
        log = []
        for n in range(0,21,5):
            phase = n//5%4
            row = self.data if not phase else f"{phase},0,0,0,0,0,1,0,50000"
            log.append(f"slices={n} {spans}\ngaps9={n} {row}")
        result = analyze(frames,"\n".join(log))
        self.assertIn("estimated gaps 0.500 ms",result)
        with self.assertRaises(ValueError):
            analyze(frames,"\n".join(log[:-1]))
