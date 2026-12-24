"""I-074. Compare actual vertex copy destinations with preceding pass reads."""
import argparse
from math import ceil
from collections import Counter
from pathlib import Path
import re
from statistics import median

from gpu_edges import LATE_SHADERS
from gpu_late import counters
from gpu_matrix import verified_frames
from gpu_nine import verify_paths
from harbour_frames import latency_rows
from route_pair import validate

FIELDS = 'uploaded rejected unknown vertex index both clear clearBytes'.split()


def screens(log):
    result = {}
    for serial, raw in re.findall(r'\blate=(\d+) (.+)', log):
        key = int(serial)
        parts = raw.split()
        if key in result or len(parts) != 5:
            raise ValueError('duplicate or missing overlap records')
        source = counters(f'late={key} ' + ' '.join(parts[:3]))[key]
        if any(r['direct'] for r in source):
            raise ValueError('unexpected index copy')
        groups = []
        for row, text in zip(source[1:], parts[3:]):
            counts = list(map(int, text.split(',')))
            if len(counts) != len(FIELDS) or min(counts) < 0:
                raise ValueError('invalid overlap counters')
            total, rejected, unknown, vertex, index, both, clear, size = counts
            if (total != row['vertex'] or sum(counts[1:-1]) != total or
                    total-rejected > row['resumed'] or size > row['vertexBytes'] or
                    size < 4096*clear or size % 4096 or bool(size) != bool(clear)):
                raise ValueError('inconsistent upload accounting')
            groups.append(dict(zip(FIELDS, counts)))
        result[key] = groups
    return result


def window(label, frames, data):
    groups = [Counter(), Counter()]
    per_frame = []
    for f in frames:
        if len(f) != 3 or f[-1]['frame'] % 5 == 0:
            continue
        # On this route the closing submission always contains b2d4 draws.
        # Reject an absent journal instead of counting a dropped line as zero.
        if f[-1]['serial'] not in data:
            raise ValueError('missing closing upload record')
        clear = 0
        for r in f:
            parts = data.get(r['serial'], [])
            if sum(g['uploaded'] for g in parts) > r['uploads']:
                raise ValueError('more uploading draws than uploads')
            for c, g in zip(groups, parts):
                c.update(g)
                clear += g['clear']
        per_frame.append(clear)
    if not per_frame:
        raise ValueError('no ordinary three-submission frames')
    n = len(per_frame)
    yield f'{label} frames={n} median disjoint={median(per_frame):.1f}'
    for name, c in zip(LATE_SHADERS[1:], groups):
        yield name + ' ' + ' '.join(f'{k}={c[k]}' for k in FIELDS)
        if c['uploaded']:
            yield (f'  disjoint={c["clear"]/c["uploaded"]:.2%} '
                   f'per frame={c["clear"]/n:.2f} KiB/frame={c["clearBytes"]/1024/n:.2f}')


def prefix(folder, missing=None, seconds=30):
    # Only parse complete lines from the chosen time window. A short check
    # must not inherit dropped submissions from the rest of a longer trace.
    log = (folder/'edges.log').read_text()
    first = None
    for hit in re.finditer(r'(?m)^.*?\bserial=\d+ frame=\d+ close=\d+ issue=(\d+)', log):
        issue = int(hit[1])
        if first is None:
            first = issue
        if issue-first > seconds*1e9:
            log = log[:hit.start()]
            break
    frames = verified_frames(log, 0, 2**63-1, missing)
    verify_paths(frames, 'combo')
    end = (frames[-1][-1]['issue'] - first)/1e9
    if end < seconds - 1:
        raise ValueError('short opening capture')
    data = screens(log)
    for lo in range(0, ceil(seconds), 30):
        hi = min(seconds, lo+30)
        selected = [f for f in frames if f[0]['issue'] >= first + lo*1e9
                    and f[-1]['issue'] < first + hi*1e9]
        yield from window(f'{lo}-{hi:g}s', selected, data)


def report(folder, sensors, missing=None):
    gaps = latency_rows((folder/'latency.txt').read_text())[0]
    log = (folder/'cost.log').read_text()
    frames = verified_frames(log, gaps[0][0], gaps[-1][1], missing)
    verify_paths(frames, 'combo')
    if any(r['privateBytes'] for f in frames for r in f):
        raise ValueError('private index activity')
    _, times, _ = validate((sensors/'selection.log').read_text(), True)
    if times[0]-gaps[0][0] < 15e9 or times[-1] > gaps[-1][1]:
        raise ValueError('incomplete route')
    data = screens(log)
    for label, start, end in [('dock', gaps[0][0], times[0]), ('leg1', *times[:2]), ('leg2', *times[2:])]:
        selected = [f for f in frames if start <= f[0]['issue'] and f[-1]['issue'] <= end]
        yield from window(label, selected, data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('sensors', type=Path, nargs='?')
    parser.add_argument('--prefix-seconds', type=float, help='read only the specified pre-dock duration')
    parser.add_argument('--missing-serial', type=int)
    args = parser.parse_args()
    if args.sensors and args.prefix_seconds is None:
        lines = report(args.folder, args.sensors, args.missing_serial)
    elif not args.sensors and args.prefix_seconds and 1 <= args.prefix_seconds <= 125:
        lines = prefix(args.folder, args.missing_serial, args.prefix_seconds)
    else:
        parser.error('provide a sensor folder or --prefix-seconds between 1 and 125')
    print(*lines, sep='\n')
