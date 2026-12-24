import unittest

from route_pair import cadence, validate
from route_trial import SECOND, TARGETS


def trace(enabled):
    lines = [f"{i+100}.000 10 11 E HarbourPresent: present={i} end={i*SECOND}"
             for i in range(30)]
    for h in sorted(TARGETS):
        lines.append(f"101.012 10 11 E HarbourLinear: {h} enabled={enabled}")
        mod = (enabled << 63) | (0x40000000001f if h.startswith("7efb") else 0x400000000001)
        lines.append(f"101.045 10 11 E HarbourCreate: {h} mod={mod:016x} dynamic=1 result=0 us=110")
    for start in (115, 121):
        lines.append(f"{start}.000 10 12 E HarbourRoute: start")
        lines.append(f"{start+4}.000 10 12 E HarbourRoute: end")
    return "\n".join(lines)


class RoutePairTest(unittest.TestCase):
    def test_fixed_modes(self):
        for enabled in (0, 1):
            t, route, costs = validate(trace(enabled), enabled)
            self.assertEqual(t, 1012000000)
            self.assertEqual(route, [s*SECOND for s in (15, 19, 21, 25)])
            self.assertEqual(sum(costs.values()), 220)

    def test_reject_mismatch_or_missing_markers(self):
        data = trace(1)
        for log in (trace(0), data.replace("dynamic=1", "dynamic=0"),
                    data.replace("mod=8", "mod=0"), data.replace("001f", "001e"), data.replace("result=0", "result=-1"),
                    data.replace("121.000", "117.000"), data.rsplit("\n", 1)[0],
                    data+"\n"+data.splitlines()[31]):
            with self.assertRaises(ValueError):
                validate(log, 1)

    def test_separate_intervals(self):
        log = []
        for i in range(1, 5):
            log.append(f"serial={i} frame={i} close=1 issue={i*30000000} ns=21000000 "
                       "draws=2000 passes=500 small=20 large=1")
            log.append(f"present={i} end={i*31000000} guest={i} result=0 us=30")
        self.assertEqual(cadence([(0, 67000000, None), (67000000, 125000000, None)],
                                 "\n".join(log)), (30, 31, 21, 67))
