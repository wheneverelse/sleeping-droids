import unittest
from gpu_spans import select,summarize


class GPUFrames(unittest.TestCase):
    def setUp(self):
        self.log = "\n".join(f"serial={i} frame={i//2} close={i%2} issue={i*100} "
                             f"ns={1000000*(i%2+1)} draws=80 passes=6 small=3 large=1"
                             for i in range(10))

    def test_upload_counts(self):
        log = self.log.replace("large=1", "large=1 uploads=7 bytes=8192 breaks=5 resumed=4 tiny=3")
        self.assertIn("Same target", summarize(select(log, 0, 900)))
        for invalid in ("tiny=6", "resumed=6", "breaks=7", "bytes=0"):
            with self.assertRaises(ValueError):
                select(log.replace("tiny=3", invalid, 1), 0, 900)

    def test_breaks_follow_higher_pass_member(self):
        a = dict(draws=110, passes=51, ns=1000000, small=1, large=0,
                 uploads=70, bytes=8192, breaks=40, resumed=39, tiny=33)
        b = dict(a, passes=1, breaks=1, resumed=1, tiny=1, bytes=16384)
        result = summarize([[a], [b], [b], [a]])
        self.assertIn("breaks +39 | same target +38 | <=16 KiB +32 | requested KiB -8.0", result)

    def test_partial_edges(self):
        frames=select(self.log,200,800)
        self.assertEqual([[r["serial"] for r in f] for f in frames],[[4,5],[6,7]])
        result=summarize(frames)
        self.assertIn("50.00%",result)
        self.assertIn("16.67%",result)
        self.assertIn("2.000",result)

    def test_missing_or_unavailable(self):
        for log in (self.log.replace("serial=4","serial=44"),self.log.replace("ns=1000000","ns=-1"),
                    self.log.replace("large=1","large=7"),self.log.replace("frame=2","frame=8")):
            with self.assertRaises(ValueError):
                select(log,0,900)

    def test_no_full_frame(self):
        with self.assertRaises(ValueError):
            select(self.log,0,200)

    def test_adjacent_comparison(self):
        from gpu_spans import contrast
        a = dict(draws=110, passes=51, ns=1000000)
        b = dict(draws=100, passes=1, ns=3000000)
        c = dict(draws=111, passes=52, ns=4000000)
        frames = [[a],[b],[c],[b],[b],[a,b],[a]]
        self.assertEqual(contrast(frames,1,0), [(50,-2)])

    def test_presentations(self):
        from gpu_spans import presentation
        log = "\n".join(f"present={i} end={i*10} guest={i//2} result=0 us={i}"
                        for i in range(6))
        gaps = [(10, 20), (20, 40)]
        summary = presentation(log, gaps)
        self.assertIn("3 queue returns", summary)
        self.assertIn("guest delta 1 | repeated samples 1", summary)
        self.assertIn("display intervals 2", summary)
        for broken in (log.replace("present=3", "present=7"), log.replace("us=", "x="), ""):
            with self.assertRaises(ValueError):
                presentation(broken, gaps)
