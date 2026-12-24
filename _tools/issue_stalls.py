"""Compare long command issue intervals with their neighbours in a display window."""
import argparse
from pathlib import Path
from statistics import median

from gpu_matrix import verified_frames
from harbour_frames import latency_rows
from issue_timing import slot, validate

NANO = 1_000_000
TIMERS = ('interval', 'threadCpu', 'remainderCpu', 'replayCpu', 'gpu')
WALL = ('rangeWall', 'lockWall', 'watchWall')


def intervals(frames, start, end):
    validate(frames)
    for prev, f in zip(frames, frames[1:]):
        if (len(f) != 3 or f[0]['serial'] != prev[-1]['serial']+1
                or prev[-1]['issue'] < start or f[-1]['issue'] > end):
            continue
        slots = [slot(a, b) for a, b in zip([prev[-1], *f[:-1]], f)]
        row = {k: sum(s[k] for s in slots)/NANO for k in TIMERS}
        for key in (*WALL, 'draws', 'singleCalls'):
            if any(r.get(key, -1) < 0 for r in f):
                raise ValueError('missing or negative ' + key)
            row[key] = sum(r[key] for r in f)/(NANO if key in WALL else 1)
        row['sampled'] = int(f[0]['frame'] % 5 == 0)
        yield row


def compare(rows):
    for name, long in [('ordinary duration', False), ('over 50 ms', True)]:
        group = [r for r in rows if (r['interval'] > 50) == long]
        yield f'{name} n={len(group)} instrumented={sum(r["sampled"] for r in group)}'
        if group:
            yield ' '.join(f'{k}={median(r[k] for r in group):.3f}'
                           for k in (*TIMERS, *WALL, 'draws', 'singleCalls'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('start', type=float, help='seconds from first presentation')
    parser.add_argument('end', type=float)
    parser.add_argument('--missing-serial', type=int)
    args = parser.parse_args()
    gaps = latency_rows((args.folder/'latency.txt').read_text())[0]
    t = gaps[0][0]
    if not 0 <= args.start < args.end <= (gaps[-1][1]-t)/1e9:
        parser.error('outside display capture')
    frames = verified_frames((args.folder/'cost.log').read_text(), t, gaps[-1][1], args.missing_serial)
    rows = list(intervals(frames, t + args.start*1e9, t + args.end*1e9))
    print(*compare(rows), sep='\n')
