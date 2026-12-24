import unittest
from paint_cost import analyze


class PaintCostTest(unittest.TestCase):
    def setUp(self):
        self.log = """open=1000 depth=2 wait=200
publish=2000 guest=9 replaced=0 merged=0
publish=2500 guest=10 replaced=1 merged=1
consume=4000 fresh=1
end=10000 fence=0 init=0 pace=0 acquire=1 draw=5 present=1 result=1000001003
open=12000 depth=2 wait=5"""
        self.gaps = [(0, 13000, None)]

    def test_coalescing(self):
        result = analyze(self.log, self.gaps)
        self.assertIn("outputs 2 | replaced 1 | requests merged 1 | fresh 1/1", result)
        self.assertIn("presents 1 | display 1", result)

    def test_invalid_window(self):
        for source in (self.log.replace("guest=10", "guest=11"),
                       self.log.replace("depth=2", "depth=3", 1),
                       self.log.replace("result=1000001003", "result=-1"),
                       self.log.replace("consume=", "missing=")):
            with self.assertRaises(ValueError):
                analyze(source, self.gaps)

    def test_submit_split(self):
        split = self.log.replace("result=", "setup=1 ui=1 prep=0 lock=1 submit=1 signal=1 result=")
        self.assertIn("Inside draw", analyze(split, self.gaps))
        with self.assertRaises(ValueError):
            analyze(split.replace("signal=1", "signal=100"), self.gaps)
