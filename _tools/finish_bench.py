"""Measure an already-running disposable Harbour benchmark and stop it on exit."""
import argparse
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

from capture_cost import GAME, PACKAGE, shell

HERE = Path(__file__).resolve().parent


def game_pid():
    pid = shell("pidof " + GAME + " || true")
    if pid and not pid.isdigit():
        raise RuntimeError("expected one Harbour game process")
    return pid


def stop(original):
    current = game_pid()
    if not current:
        return
    if current != original:
        raise RuntimeError("game restarted, refusing to stop a different session")
    shell("am", "force-stop", PACKAGE)
    if game_pid():
        raise RuntimeError("game still running, check device immediately")
    print("Harbour stopped and game PID cleared.", flush=True)


def check_thermal():
    match = re.search(r"^\s*Thermal Status:\s*(\d+)", shell("dumpsys", "thermalservice"), re.M)
    if not match or int(match[1]) >= 2:
        raise RuntimeError("thermal status unavailable or at least 2, ending benchmark")


def run(seconds, gpu=False):
    pid = game_pid()
    if not pid:
        raise RuntimeError("no Harbour game process")
    children = []
    try:
        check_thermal()
        deadline = time.monotonic() + seconds + 10
        for script, duration, flag in (("odin_usage.py", seconds-1, "--conditions"),
                                       ("capture_cost.py", seconds, "--gpu" if gpu else "--display-only")):
            children.append(subprocess.Popen([sys.executable, "-B", str(HERE/script),
                                              "--seconds", str(duration), flag]))
        while True:
            results = [child.poll() for child in children]
            if any(code not in (0, None) for code in results):
                raise RuntimeError("sampler failed")
            if all(code == 0 for code in results):
                return
            if time.monotonic() >= deadline or game_pid() != pid:
                raise RuntimeError("benchmark timed out or game PID changed")
            check_thermal()
            time.sleep(0.5)
    finally:
        try:
            stop(pid)
        finally:
            for child in children:
                if child.poll() is None:
                    child.terminate()
                    try:
                        child.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.wait()


def interrupted(*_):
    raise KeyboardInterrupt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=32)
    parser.add_argument("--gpu", action="store_true", help="capture retired GPU timestamps")
    parser.add_argument("--stop-after", action="store_true", required=True,
                        help="force-stop this test session, losing unsaved progress")
    args = parser.parse_args()
    if not 3 <= args.seconds <= 120:
        parser.error("use 3 to 120 seconds")
    signal.signal(signal.SIGTERM, interrupted)
    try:
        run(args.seconds, args.gpu)
    except (RuntimeError, OSError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        sys.exit(f"Benchmark interrupted ({exc}). Check device if shutdown was not confirmed.")
