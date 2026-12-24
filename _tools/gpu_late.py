"""I-073. Attribute selected draw uploads and check actual private-copy activity."""
import argparse
from collections import Counter
from pathlib import Path
import re
from statistics import median

from gpu_edges import LATE_SHADERS
from gpu_hotindex import ordinary_rows, summarize, match
from gpu_matrix import verified_frames
from gpu_rank9 import rank, metadata
from gpu_nine import tags
from harbour_frames import latency_rows
from opening_retry import clock_samples
from route_memory import verify
from route_pair import validate

KEYS = 'draws ready index vertex both other direct kept resumed vertexBytes'.split()


def counters(log):
    result = {}
    for key, raw in re.findall(r'\blate=(\d+) (.+)', log):
        serial = int(key)
        if serial in result or len(raw.split()) != len(LATE_SHADERS):
            raise ValueError('duplicate or partial upload groups')
        rows = []
        for token in raw.split():
            values = list(map(int, token.split(',')))
            if len(values) != len(KEYS) or min(values) < 0:
                raise ValueError('invalid upload counters')
            n, ready, index, vertex, both, other, direct, kept, resumed, size = values
            if (max(ready, index+vertex-both, other, resumed) > n or both > min(index, vertex)
                    or not kept <= direct <= ready or bool(size) != bool(vertex)):
                raise ValueError('inconsistent upload activity')
            rows.append(dict(zip(KEYS, values)))
        result[serial] = rows
    return result


def records(frames, log, clocks):
    data = counters(log)
    for mode in (0, 1):
        arm = [f for f in frames if f[0]['frame']//31%2 == mode]
        if not arm:
            raise ValueError('missing trial arm')
        # An inactive path is a useful negative result. Never time it as a win.
        verify(arm, 'base', private_index=bool(mode), rgba_override=1, require_copies=False)
    groups = {}
    for f in frames:
        totals = [Counter() for _ in LATE_SHADERS]
        for r in f:
            if (r['depth8Plan'], r['depth8On'], r['zPlan'], r['zOn']) != (3, 1, 3, 1):
                raise ValueError('depth controls changed')
            tagged = data.get(r['serial'], [])
            if sum(row['direct'] for row in tagged) != r['direct'] or (
                    not r['indexMode'] and r['privateBytes']):
                raise ValueError('unaccounted private copies')
            if sum(row['draws'] for row in tagged) > r['draws']:
                raise ValueError('group draws exceed submission')
            for total, row in zip(totals, tagged):
                total.update(row)
        groups[f[0]['frame']] = totals
    for row in ordinary_rows(frames, clocks, False):
        row['groups'] = groups[row['frame']]
        yield row


def window(label, rows):
    yield f'{label} ordinary={len(rows)}'
    for mode in (0, 1):
        arm = [r for r in rows if r['block'] % 2 == mode]
        if not arm:
            yield 'insufficient coverage'
            return
        for i, shader in enumerate(LATE_SHADERS):
            counts = Counter()
            for row in arm:
                counts.update(row['groups'][i])
            yield f'  mode={mode} frames={len(arm)} {shader} ' + ' '.join(
                f'{key}={counts[key]}' for key in KEYS)
    active = sum(bool(r['direct']) for r in arm)
    yield f'active trial frames={active}/{len(arm)}'
    if not active:
        yield 'no eligible private copies, timing suppressed'
        return
    for equal in (False, True):
        pairs = list(match(rows, equal))
        hits = sum(bool(b['direct']) for a, b in pairs)
        yield f'equal={equal} active matched trials={hits}/{len(pairs)}'
        if len(pairs) >= 30 and hits < 30:
            yield 'insufficient active matches, timing suppressed'
            return
        if hits >= 30:
            votes = {}
            for a, b in pairs:
                votes.setdefault(b['block'], []).append(b['gpu'] - a['gpu'])
            yield f'  faster blocks={sum(median(v)<0 for v in votes.values())}/{len(votes)}'
    yield from summarize(label, rows)


def report(folder, sensors, missing=None):
    gaps = latency_rows((folder/'latency.txt').read_text())[0]
    log = (folder/'cost.log').read_text()
    frames = verified_frames(log, gaps[0][0], gaps[-1][1], missing)
    _, times, _ = validate((sensors/'selection.log').read_text(), True)
    if times[0]-gaps[0][0] < 15e9 or times[-1] > gaps[-1][1]:
        raise ValueError('incomplete route')
    rows = list(records(frames, log, list(clock_samples(sensors))))
    if not any(r['direct'] for f in frames for r in f):
        # Both arms executed the original index path. Rank the residual work,
        # keeping sampled pass timings separate from ordinary draw counters.
        data, _ = tags('\n'.join(line for line in log.splitlines()
                                 if 'slices=' in line or 'nine=' in line))
        chunks = metadata(log)
        dock = [f for f in frames if f[-1]['issue'] < times[0]]
        yield from rank('dock', dock, data, chunks)
    for name, a, b in [('dock', gaps[0][0], times[0]), ('leg1', *times[:2]), ('leg2', *times[2:])]:
        yield from window(name, [r for r in rows if a <= r['start'] and r['end'] <= b])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('sensors', type=Path)
    parser.add_argument('--missing-serial', type=int)
    args = parser.parse_args()
    print(*report(args.folder, args.sensors, args.missing_serial), sep='\n')
