import tempfile
import unittest
from pathlib import Path
from subprocess import TimeoutExpired
from unittest.mock import patch

import route_window as route


class RouteWindow(unittest.TestCase):
    def test_duration(self):
        self.assertEqual(route.duration('quick', None), 30)
        self.assertEqual(route.duration('full', None), 125)
        with tempfile.TemporaryDirectory() as tmp:
            reference = Path(tmp)
            (reference/'started').write_text('200')
            (reference/'thermal').write_text('200 0\n393 0\n')
            with self.assertRaises(ValueError):
                route.duration('half', reference)
            (reference/'leg2.png').touch()
            self.assertEqual(route.duration('half', reference), 96.5)

    @patch('route_window.subprocess.Popen')
    @patch('route_window.shell')
    def test_only_stop_current_short_run(self, shell, popen):
        for mode, current in [('quick','7'), ('full','7'), ('quick','8')]:
            with tempfile.TemporaryDirectory() as tmp, patch.object(route, 'PRIVATE', Path(tmp)):
                shell.reset_mock()
                shell.side_effect = ['7', current, '']
                popen.return_value.wait.side_effect = [TimeoutExpired('adb', 30), 0]
                if current == '7':
                    route.capture(Path(tmp), '7', mode)
                else:
                    with self.assertRaises(RuntimeError):
                        route.capture(Path(tmp), '7', mode)
                if mode == 'quick' and current == '7':
                    shell.assert_called_with('am', 'force-stop', route.PACKAGE)
                else:
                    self.assertEqual(shell.call_count, 2)
