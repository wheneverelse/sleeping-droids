import unittest
from route_trial import SECOND, TARGETS, first_use, markers


class RouteTrialTest(unittest.TestCase):
    def setUp(self):
        self.lines = [f"{i+100}.000 10 11 E HarbourPresent: present={i} end={i*SECOND}"
                      for i in range(30)]
        for t, enabled in ((101, 0), (111, 1)):
            for h in sorted(TARGETS):
                self.lines.append(f"{t}.021 10 11 E HarbourLinear: {h} enabled={enabled}")
        self.lines.extend(["118.005 10 12 E HarbourRoute: start",
                           "122.015 10 12 E HarbourRoute: end"])

    def test_alignment(self):
        self.assertEqual(markers(self.lines)[:4],
                         (11021000000, 11021000000, 18005000000, 22015000000))

    def test_reject_incomplete_or_unstable_capture(self):
        for bad in [self.lines[:-1], self.lines[:-3]+self.lines[-2:],
                    self.lines+["130.110 10 11 E HarbourPresent: present=30 end=30000000000"],
                    self.lines+["123.000 10 11 E HarbourLinear: e81e6c22e281a024 enabled=0"],
                    self.lines[:-1]+["121.000 10 12 E HarbourRoute: end"]]:
            with self.assertRaises(ValueError):
                markers(bad)

    def test_distinguish_late_display_gap_from_queue_delay(self):
        log = "HarbourPresent: present=10 end=980000000\nHarbourPresent: present=11 end=1040000000"
        gaps = [(970000000, 1003000000, None), (1835000000, 1902000000, None)]
        self.assertEqual(first_use(gaps, log, SECOND), [
            "queue return relative start=-20.000 ms interval=60.000 ms",
            "display relative start=-30.000 ms interval=33.000 ms",
            "display relative start=+835.000 ms interval=67.000 ms"])
