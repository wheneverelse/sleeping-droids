"""Capture a timed prefix after game confirmation inside the save-safe route harness."""
import argparse
from pathlib import Path
import subprocess
import time

from capture_cost import GAME, PRIVATE, shell
from measure import PACKAGE


def duration(mode, reference):
    if mode == 'quick':
        return 30
    if mode == 'full':
        # Return control to the dock detector before the first screenshot.
        return 125
    if mode != 'half':
        raise ValueError('unknown route mode')
    start = int((reference/'started').read_text())
    end = int((reference/'thermal').read_text().splitlines()[-1].split()[0])
    if not (reference/'leg2.png').is_file() or not 150 <= end-start <= 300:
        raise ValueError('expected a completed two-leg reference')
    return (end-start)/2


def capture(folder, pid, mode, reference=None):
    if not folder.resolve().is_relative_to(PRIVATE.resolve()):
        raise ValueError('use a private route folder')
    seconds = duration(mode, reference)
    if not pid.isdigit() or shell('pidof', GAME) != pid:
        raise ValueError('game PID changed')
    with (folder/'edges.log').open('x') as log:
        reader = subprocess.Popen(['adb','logcat','--pid='+pid,'-v','epoch','-T','1',
                                   '-s','HarbourGPU:E'], stdout=log)
        try:
            try:
                reader.wait(timeout=seconds)
            except subprocess.TimeoutExpired:
                pass
            else:
                raise RuntimeError('logcat stopped early')
            if shell('pidof', GAME) != pid:
                raise RuntimeError('game PID changed')
            if mode != 'full':
                shell('am', 'force-stop', PACKAGE)
        finally:
            reader.terminate()
            try:
                reader.wait(timeout=3)
            except subprocess.TimeoutExpired:
                reader.kill()
                reader.wait()
    print(f'{mode} prefix {seconds:g} seconds')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('pid')
    parser.add_argument('mode', choices=('quick','half','full'))
    parser.add_argument('--reference', type=Path)
    args = parser.parse_args()
    if args.mode == 'half' and not args.reference:
        parser.error('half requires --reference from a completed full route')
    capture(args.folder, args.pid, args.mode, args.reference)
