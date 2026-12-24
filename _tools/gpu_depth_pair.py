"""I-069. Compare paired depth reads and writes with fixed direct colour resolves."""
import argparse
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

from gpu_display import comparable
from gpu_hotindex import ordinary_rows
from gpu_matrix import verified_frames
from gpu_nine import profile, tags
from harbour_frames import latency_rows
from opening_retry import clock_samples
from route_memory import verify
from route_pair import validate

BLOCK = 20
COUNTERS = ('depth8Loads', 'zWrites', 'rgba')


def records(frames, clocks, plan=2):
    if plan not in (1,2):
        raise ValueError('expected alternating depth plan')
    verify(frames, 'base', rgba_override=1)
    counts = {}
    for f in frames:
        frame = f[0]['frame']
        enabled = int(frame // BLOCK % 2 == (plan == 1))
        for r in f:
            if (r.get('depth8Plan') != plan or r.get('zPlan') != plan or
                    r.get('depth8On') != enabled or r.get('zOn') != enabled or r['privateBytes']):
                raise ValueError('unexpected depth schedule or private index bytes')
            for key in COUNTERS[:2]:
                if r.get(key, -1) < 0 or (not enabled and r[key]):
                    raise ValueError('unexpected depth activity')
        counts[frame] = {key: sum(r[key] for r in f) for key in COUNTERS}
    for row in ordinary_rows(frames, clocks, False, block_size=BLOCK):
        # Plan 2 enables even blocks. The shared matcher expects odd trial blocks.
        row['block'] += int(plan == 2)
        row.update(counts[row['frame']])
        yield row


def window(label, rows):
    yield f'{label} ordinary={len(rows)}'
    for mode in (0, 1):
        group = [r for r in rows if r['block'] % 2 == mode]
        if not group:
            yield '  insufficient coverage'
            return
        yield f'  mode={mode} n={len(group)} ' + ' '.join(
            f'{key}={mean(r[key] for r in group):.3f}' for key in (*COUNTERS, 'gpu', 'cpu'))
    for equal, limit in ((False, False), (True, False), (True, True)):
        pairs = comparable(rows, equal, limit)
        prefix = f'  equal={equal} matchPasses={limit} pairs={len(pairs)}'
        if len(pairs) < 30:
            yield prefix + ' insufficient'
            continue
        if not all(b['depth8Loads'] and b['zWrites'] and a['rgba'] and b['rgba']
                   for a, b in pairs):
            raise ValueError('missing matched path activity')
        gpu = [b['gpu'] - a['gpu'] for a, b in pairs]
        yield (prefix + f' wins={sum(d < 0 for d in gpu)} meanGPU={mean(gpu):+.3f} ' +
               ' '.join(f'{k}={median(b[k]-a[k] for a,b in pairs):+.3f}' for k in
                        ('gpu', 'gpu1', 'gpu2', 'gpu3', 'cpu', 'interval', 'passes')))
        # Consecutive frames share workload. Give each trial block one vote too.
        blocks = defaultdict(list)
        for a, b in pairs:
            blocks[b['block']].append(b['gpu']-a['gpu'])
        votes = [median(values) for values in blocks.values()]
        yield f'  faster trial blocks={sum(v < 0 for v in votes)}/{len(votes)} median={median(votes):+.3f}'
        for direction in (-1, 1):
            deltas = [b['gpu']-a['gpu'] for a, b in pairs if b['block']-a['block'] == direction]
            if deltas:
                yield f'  trial offset {direction:+d} n={len(deltas)} median GPU={median(deltas):+.3f}'


def opening(log, missing=None, plan=2):
    frames = verified_frames(log, 0, 2**63-1, missing)
    rows = [r for r in records(frames, [], plan) if r['draws'][2] >= 2000]
    if not rows:
        raise ValueError('no large opening frames')
    budget = 1000/30
    yield f'opening n={len(rows)} command CPU over budget={sum(r["cpu"] > budget for r in rows)}'
    yield f'summed GPU over budget={sum(r["gpu"] > budget for r in rows)}'
    yield f'both over budget={sum(min(r["gpu"], r["cpu"]) > budget for r in rows)}'
    yield from window('opening', rows)


def report(folder, sensors, missing=None, detail=False, plan=2):
    gaps = latency_rows((folder/'latency.txt').read_text())[0]
    log = (folder/'cost.log').read_text()
    frames = verified_frames(log, gaps[0][0], gaps[-1][1], missing)
    _, times, _ = validate((sensors/'selection.log').read_text(), True)
    if times[0]-gaps[0][0] < 15e9 or times[-1] > gaps[-1][1]:
        raise ValueError('incomplete route')
    rows = list(records(frames, list(clock_samples(sensors)), plan))
    for label, a, b in [('dock', gaps[0][0], times[0]), ('leg1', *times[:2]), ('leg2', *times[2:])]:
        yield from window(label, [r for r in rows if a <= r['start'] and r['end'] <= b])

    if detail:
        metadata = tags(log)
        for mode in (0, 1):
            yield f'dock sampled mode={mode}'
            group = [f for f in frames if f[-1]['issue'] < times[0] and f[0]['depth8On'] == mode]
            yield from profile(group, metadata)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('sensors', type=Path)
    parser.add_argument('--missing-serial', type=int)
    parser.add_argument('--opening-missing', type=int, help='audited missing opening serial')
    parser.add_argument('--opening', action='store_true', help='also inspect heavy opening frames')
    parser.add_argument('--detail', action='store_true', help='profile sampled dock segments')
    parser.add_argument('--plan', type=int, choices=(1,2), default=2)
    args = parser.parse_args()
    for line in report(args.folder, args.sensors, args.missing_serial, args.detail, args.plan):
        print(line)
    if args.opening:
        for line in opening((args.sensors/'edges.log').read_text(), args.opening_missing, args.plan):
            print(line)
