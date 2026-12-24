import unittest

from resolve_trace import LIGHTING, lighting_shape, parse, report

WRITE = ("write f=15 i=1 shader=2 w=1200 h=704 groups=1650 owners=1 single=1 owner=1 "
         "resource=5 depth=0 samples=0 pitch=32 origin=1 priorWrite=1 priorCompute=0 "
         "src=5 srcPitch=32 srcX=0 srcY=0 dst=26 number=0 bias=-2 endian=1 swap=0 "
         "array=0 dstPitch=1216 dstX=0 dstY=0 select=0 size=6758400 clear=0 scaled=0")
READ = ("read f=15 i=1 bytes=8 w=1200 h=704 pitch=1216 size=6758400 overlaps=1 "
        "latest=1 covers=1 same=1 age=1")
SECOND = WRITE.replace("i=1", "i=2").replace("priorWrite=1 priorCompute=0",
                                            "priorWrite=0 priorCompute=1")
END = "end f=15 count=2 loads=1"


def log(*records):
    return "\n".join("1.234 123 456 E HarbourResolve: " + r for r in records)


class ResolveTest(unittest.TestCase):
    def test_screen_shape_and_rank(self):
        from resolve_trace import SCREEN, screen_shape, extent_summary
        screen = dict(SCREEN,clear=1)
        self.assertTrue(screen_shape(screen))
        self.assertTrue(screen_shape(dict(screen, clear=0)))
        for key in SCREEN:
            self.assertFalse(screen_shape(dict(screen, **{key:screen[key]+1})))
        small = dict(screen,w=8,size=4096)
        lines = list(extent_summary([(15,[small,screen],[]),(30,[screen],[])]))
        self.assertIn('per frame=1..1',lines[0])
        self.assertIn('extent per frame=3768320 writes=2',lines[1])
        self.assertIn('extent per frame=2048 writes=1',lines[2])

    def test_join_and_shapes(self):
        later = WRITE.replace("i=1", "i=3").replace("shader=2", "shader=6")
        capture = log(WRITE, SECOND, READ, later, END.replace("count=2", "count=3"))
        capture += "\nE HarbourOther: write address=0xdeadbeef\n"
        capture += log(WRITE, SECOND, READ, END).replace("f=15", "f=30")
        output = report(capture)
        self.assertIn("frames=2 reads=2 1200x704 RGBA16 reads=2 joined=2", output)
        self.assertIn("write f=15 i=1 shader=2", output)
        self.assertIn("bias=-2", output)
        self.assertEqual(output.count("sourceMatch=1 formatMatch=1 extentMatch=1"), 2)
        self.assertIn("all writes=5 single=5 pitch+origin=5 matched priorWrite=3 priorCompute=2", output)
        self.assertIn("writes=4 single=4 pitch+origin=4 matched priorWrite=2 priorCompute=2", output)
        self.assertIn("src=5 shader=6", output)
        self.assertNotIn("deadbeef", output)

    def test_partial_and_unmatched(self):
        partial = SECOND.replace("src=5", "src=7").replace("dst=26", "dst=6")
        read = READ.replace("latest=1", "latest=2").replace("age=1", "age=0")
        read = read.replace("covers=1", "covers=0").replace("overlaps=1", "overlaps=2")
        empty = READ.split("overlaps")[0] + "overlaps=0 latest=0 covers=0 same=0 age=0"
        narrow = read.replace("i=1", "i=3").replace("bytes=8", "bytes=4")
        output = report(log(empty, WRITE, partial, read.replace("i=1", "i=2"),
                            narrow, END.replace("loads=1", "loads=3")))
        self.assertIn("RGBA16 reads=2 joined=1", output)
        self.assertIn("no overlapping write", output)
        self.assertIn("write f=15 i=2", output)
        self.assertIn("sourceMatch=0 formatMatch=0 extentMatch=0", output)

    def test_ownership_filters(self):
        for old, new in (("pitch=32", "pitch=31"), ("origin=1", "origin=0"),
                         ("single=1", "single=0")):
            with self.subTest(old=old):
                output = report(log(WRITE.replace(old, new), SECOND, READ, END))
                self.assertIn("pitch+origin=1 matched priorWrite=0 priorCompute=1", output)

    def test_lighting_requires_exact_shape(self):
        self.assertTrue(lighting_shape(dict(LIGHTING, priorWrite=1)))
        for key in LIGHTING:
            with self.subTest(key=key):
                self.assertFalse(lighting_shape({**LIGHTING, key: LIGHTING[key]+1}))

    def test_missing_and_incomplete(self):
        full = log(WRITE, SECOND, READ, END)
        for bad in ("", "E Other: end", log(SECOND, READ, END), log(WRITE, READ, END),
                    log(WRITE, SECOND, END), log(WRITE, SECOND, READ),
                    full.replace("f=15", "f=16"), full + "\n" + full,
                    full + "\n" + full.replace("f=15", "f=45"),
                    log(WRITE, "end f=30 count=1 loads=0"), full.replace("scaled=0", ""),
                    full.replace("loads=1", "loads=2"), full.replace("count=2", "count=3"),
                    full.replace("read f=15 i=1", "read f=15 i=2"),
                    full.replace("i=2", "i=1"), full.replace("age=1", "age=0"),
                    full.replace("latest=1", "latest=0"), full.replace("latest=1", "latest=3"),
                    full.replace("overlaps=1", "overlaps=2"), full.replace("same=1", "same=2"),
                    full.replace("bias=-2", "bias=-2 bias=0")):
            with self.subTest(case=bad), self.assertRaises(ValueError):
                parse(bad)

    def test_no_cross_frame_join(self):
        first = log(WRITE, SECOND, READ, END)
        second = log(READ, "end f=15 count=0 loads=1").replace("f=15", "f=30")
        with self.assertRaisesRegex(ValueError, "latest"):
            parse(first + "\n" + second)

    def test_depth_candidates(self):
        from resolve_trace import decode, depth_shape, depth_summary
        _, w = decode(WRITE)
        w.update(shader=0, owners=1, single=1, resource=0, depth=1, samples=0,
                 pitch=15, origin=1, priorWrite=1, priorCompute=0, src=0,
                 srcPitch=15, srcX=0, srcY=0, dst=22, number=0, bias=0,
                 endian=2, swap=0, array=0, dstPitch=1216, dstX=0,
                 dstY=0, select=0, size=3424256, clear=0, scaled=0, groups=1672)
        self.assertTrue(depth_shape(w))
        for key in ('depth','samples','src','endian','clear','dstPitch','origin','w','size'):
            self.assertFalse(depth_shape(dict(w, **{key:w[key]+1})))
        self.assertIn('per frame=0..2', depth_summary([(15,[w,w],[]),(30,[],[])]))
