import unittest

from route_clocks import busy, ticks


class RouteClocks(unittest.TestCase):
    def test_hotplug_and_guest_accounting(self):
        data = ticks(['t 0','cpu6 10 5 0 15 0 0 0 0 5 0',
                      't 1','cpu6 20 5 0 22 3 0 0 0 15 0','cpu7 100 0 0 0 0 0 0 0',
                      't 2','cpu7 102 0 0 8 0 0 0 0'])
        self.assertEqual(busy(data, [6]),'50.0%')
        self.assertEqual(busy(data, [7]),'20.0%')
        self.assertEqual(busy(data, [6,7]),'40.0%')
        self.assertEqual(busy(data, [0]),'unavailable')

    def test_reject_partial_rows(self):
        with self.assertRaises(ValueError):
            ticks(['t 0','cpu6 1 2'])

    def test_alignment_and_placement(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from route_clocks import report, SECOND
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d/'sync').write_text('100000000000 0 0 100000000000')
            (d/'selection.log').write_text('')
            (d/'clock.txt').write_text(''.join(
                f'{t} 0-7 2400000 3513600 1100000000\n' for t in range(41)))
            (d/'load.txt').write_text(''.join(
                f't {t}\ncpu6 {t} 0 0 {t} 0 0 0 0\n' for t in range(41)))
            (d/'command.txt').write_text('20.5 2 80\n21.5 6 90\n')
            marks = [(s*SECOND, k) for s,k in zip((120,124,127,131), ['start','end']*2)]
            with patch('route_clocks.events', return_value=(0, [], marks, [])):
                results = list(report(d))
            self.assertIn('high=3513.6/3513.6/3513.6', results[2])
            self.assertIn('GPU=1100/1100/1100', results[2])
            self.assertIn('6=50.0%', results[2])
            self.assertIn('command last on 6-7=1/2', results[2])
