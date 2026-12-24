"""I-079. Split segment seven into gaps, internal passes and guest shader groups."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re
from statistics import mean, median

from gpu_eight import decode
from gpu_matrix import verified_frames
from gpu_nine import verify_paths
from gpu_rank9 import classify, metadata, opening_prefix
from gpu_slices import EXTENDED, segments
from harbour_frames import latency_rows
from route_pair import validate


def samples(log):
    data = {}
    for kind, serial, payload in re.findall(r'\b(seven|slices)=(\d+) (.+)', log):
        key = kind, int(serial)
        if key in data:
            raise ValueError('duplicate segment record')
        data[key] = payload
    return data, metadata(log, 7)


def entries(raw, info, phase, span):
    pairs = raw.split()
    if len(info) != len(pairs) or len(pairs) != len(range(phase, span[2], 4)):
        raise ValueError('incomplete segment seven rotation')
    if not pairs:
        return
    decoded = list(decode(raw, phase, span))
    for i, (line, token) in enumerate(zip(pairs, info)):
        _, _, _, draws, mask, _, _ = map(int, line.split(','))
        guest = classify(token, draws, mask)
        yield decoded[2*i]
        kind, family, ns = decoded[2*i+1]
        yield kind, family, ns
        if guest:
            yield 'guest', guest[0], ns


def rank(label, frames, data, chunks):
    phases = Counter()
    spans = []
    groups = defaultdict(list)
    for frame in frames:
        row = frame[-1]
        if len(frame) != 3 or row['frame'] % 5 or row['draws'] < 2000:
            continue
        serial, phase = row['serial'], row['frame']//5 % 4
        span = segments(data.get(('slices', serial), ''), row['ns'])[6]
        spans.append(span[0])
        phases[phase] += 1
        for kind, name, ns in entries(data.get(('seven', serial), ''),
                                      chunks.get(serial, []), phase, span):
            groups[kind, name].append((phase, ns))
    yield f'{label} n={len(spans)} phases={dict(sorted(phases.items()))}'
    if len(phases) < 4 or min(phases.values()) < 3:
        yield 'insufficient rotations'
        return
    yield f'segment 7 mean={mean(spans)/1e6:.3f} ms'
    # Guest rows subdivide the pass totals. Never add them a second time.
    covered = 0
    for kind in ('gap', 'pass', 'guest'):
        costs = []
        for (category, name), hits in groups.items():
            if category != kind:
                continue
            ms = sum(ns/phases[p] for p, ns in hits)/1e6
            count = sum(1/phases[p] for p, _ in hits)
            costs.append((ms, name, count, len(hits), median(ns for _, ns in hits)/1000))
        subtotal = sum(x[0] for x in costs)
        if kind != 'guest':
            covered += subtotal
        yield f'{kind} estimate={subtotal:.3f} ms'
        for ms, name, count, n, us in sorted(costs, reverse=True):
            yield f'  {ms:.4f} ms {name} hits/frame={count:.2f} samples={n} median_us={us:.2f}'

    yield f'rotation estimate minus segment mean={covered-mean(spans)/1e6:+.3f} ms'


def profiles(frames, data):
    """Keep the resolve workgroup counts in order, including earlier segments."""
    groups = defaultdict(list)
    for f in frames:
        row = f[-1]
        if len(f) != 3 or row['draws'] < 2000 or row['frame'] % 5:
            continue
        spans = segments(data['slices',row['serial']], row['ns'])
        if len(spans[0]) != EXTENDED:
            raise ValueError('missing dispatch breakdown')
        groups[tuple(span[7] for span in spans)].append(f)
    return groups


def profile_summary(label, groups):
    for counts, group in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        yield (f'{label} resolve groups={counts} total={sum(counts)} '
               f'frames={len(group)}')


def verified_window(log, start, end, missing):
    if not isinstance(missing, tuple):
        return verified_frames(log, start, end, missing)
    first, last = missing
    rows = [(int(n), int(t)) for n,t in re.findall(
        r'\bserial=(\d+) frame=\d+ close=\d+ issue=(\d+)',log) if start <= int(t) <= end]
    holes = [(a,b) for a,b in zip(rows,rows[1:]) if a[0]+1 != b[0]]
    if (not 1 <= last-first <= 2 or len(holes) != 1 or
            (holes[0][0][0]+1, holes[0][1][0]-1) != missing):
        raise ValueError('expected one audited gap of two or three submissions')
    a,b = holes[0]
    left = verified_frames(log,start,a[1])
    right = verified_frames(log,b[1],end)
    lo,hi = left[-1][0]['frame']+1,right[0][0]['frame']-1
    if not 0 <= hi-lo <= 2 or not 0 < right[0][0]['issue']-left[-1][-1]['issue'] <= 200_000_000:
        raise ValueError('unexpected frame gap')
    print(f'Excluded frames {lo} through {hi} around missing serials {first} through {last}')
    return left + right


def report(folder, sensors=None, missing=None, split=False):
    if sensors is None:
        log = opening_prefix((folder/'edges.log').read_text())
        start, end = 0, 2**63-1
    else:
        gaps = latency_rows((folder/'latency.txt').read_text())[0]
        start, end = gaps[0][0], gaps[-1][1]
        log = (folder/'cost.log').read_text()
    frames = verified_window(log, start, end, missing)
    verify_paths(frames, 'combo')
    data, chunks = samples(log)
    if sensors is None:
        yield from rank('opening', frames, data, chunks)
        return
    _, times, _ = validate((sensors/'selection.log').read_text(), True)
    if times[0]-start < 15e9 or times[-1] > end:
        raise ValueError('incomplete route')
    dock = [f for f in frames if f[-1]['issue'] < times[0]]
    moving = [f for f in frames if any(a <= f[0]['issue'] and f[-1]['issue'] <= b
                                      for a,b in (times[:2],times[2:]))]
    yield from rank('dock', dock, data, chunks)
    yield from rank('movement', moving, data, chunks)
    if split:
        base = profiles(dock, data)
        motion = profiles(moving, data)
        yield from profile_summary('dock', base)
        yield from profile_summary('movement', motion)
        if base:
            common = max(base, key=lambda counts: len(base[counts]))
            same = motion.get(common, [])
            other = [f for counts, group in motion.items() if counts != common for f in group]
            for label, group in [('matching resolve counts',same), ('other resolve counts',other)]:
                yield from rank(label, group, data, chunks)
        midpoint = (start+times[0])//2
        for label,a,b in [('early dock',start,midpoint),('late dock',midpoint,times[0])]:
            group = [f for f in dock if a <= f[0]['issue'] and f[-1]['issue'] < b]
            yield from rank(label, group, data, chunks)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('sensors', type=Path, nargs='?')
    gap = parser.add_mutually_exclusive_group()
    gap.add_argument('--missing-serial', type=int)
    gap.add_argument('--missing-range', type=int, nargs=2)
    parser.add_argument('--split', action='store_true', help='also rank each half of the dock')
    args = parser.parse_args()
    if args.split and not args.sensors:
        parser.error('--split requires a full route')
    print(*report(args.folder, args.sensors, tuple(args.missing_range) if args.missing_range else args.missing_serial, args.split), sep='\n')
