import unittest
from unittest.mock import patch, call
import finish_bench as b


class Cleanup(unittest.TestCase):
    @patch("finish_bench.shell", return_value="51")
    def test_restarted_game(self, shell):
        with self.assertRaises(RuntimeError):
            b.stop("50")
        self.assertEqual(shell.call_count, 1)

    @patch("finish_bench.shell", return_value="")
    def test_no_session(self, shell):
        with self.assertRaises(RuntimeError):
            b.run(5)
        self.assertEqual(shell.call_count, 1)

    @patch("finish_bench.subprocess.Popen")
    @patch("finish_bench.shell")
    def test_heat(self, shell, popen):
        shell.side_effect = ["51", " Thermal Status: 2", "51", "", ""]
        with self.assertRaisesRegex(RuntimeError, "thermal"):
            b.run(5)
        popen.assert_not_called()
        self.assertIn(call("am", "force-stop", b.PACKAGE), shell.call_args_list)

    @patch("finish_bench.subprocess.Popen")
    @patch("finish_bench.shell")
    def test_finish_and_failure(self, shell, popen):
        for result in (0, 1, KeyboardInterrupt()):
            shell.side_effect = ["51", "Thermal Status: 0", "51", "", ""]
            popen.return_value.poll.side_effect = [result, 0, 0, 0]
            if result == 0:
                b.run(5)
            else:
                with self.assertRaises((RuntimeError, KeyboardInterrupt)):
                    b.run(5)
            self.assertEqual(shell.call_args_list[-2], call("am", "force-stop", b.PACKAGE))
