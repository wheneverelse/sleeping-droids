import unittest
from unittest.mock import patch

from gpu_experiment import MODES, ORDER, cycle
from gpu_matrix import TARGETS, windows, verified_frames


class MatrixTest(unittest.TestCase):
    def setUp(self):
        self.frames = []
        self.changes = []
        previous = None
        for i, mode in enumerate(ORDER):
            shaders, index = MODES[mode]
            if shaders != previous:
                for h in sorted(TARGETS):
                    self.changes.append((i*4_000_000_000, h, f"enabled={shaders}"))
                previous = shaders
            for n in range(120):
                self.frames.append([dict(issue=i*4_000_000_000+n*33_333_333,
                                         indexMode=index, direct=42*index)])

    def test_verified_modes_and_trim(self):
        blocks = windows(self.frames, self.changes)
        self.assertEqual([b[0] for b in blocks], list(ORDER))
        self.assertTrue(all(60 <= len(b[3]) < 100 for b in blocks))

    def test_bad_selection_or_missing_work(self):
        with self.assertRaises(ValueError):
            windows(self.frames, self.changes[:-1])
        self.frames[300][0]["direct"] = 0
        with self.assertRaises(ValueError):
            windows(self.frames, self.changes)

    def test_explicit_gap_drops_unbounded_frames(self):
        def log(exclude):
            return "\n".join(
                f"serial={n} frame={n} close=1 issue={n*100} ns=10 draws=1 passes=1 small=1 large=0"
                for n in range(10) if n not in exclude)
        with self.assertRaises(ValueError):
            verified_frames(log({4}), 0, 900)
        with self.assertRaises(ValueError):
            verified_frames(log({4,7}), 0, 900, 4)
        with self.assertRaises(ValueError):
            verified_frames(log({4}), 0, 900, 3)
        frames = verified_frames(log({4}), 0, 900, 4)
        self.assertEqual([f[0]["serial"] for f in frames], [1,2,3,6,7,8,9])

    def test_clears_on_interruption(self):
        with patch("gpu_experiment.shell", side_effect=["42", "", "", "42", "42"]), \
             patch("gpu_experiment.time.sleep", side_effect=[None, KeyboardInterrupt]), \
             patch("gpu_experiment.switch") as switch:
            with self.assertRaises(KeyboardInterrupt):
                cycle()
            self.assertEqual([call.args[0] for call in switch.call_args_list],
                             ["off", "shaders", "off"])
