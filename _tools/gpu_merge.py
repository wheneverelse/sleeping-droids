"""I-077. Measure guarded pairs in alternating blocks with fixed depth and colour."""
import argparse
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

from gpu_display import comparable
from gpu_hotindex import ordinary_rows
from gpu_matrix import verified_frames
from gpu_nine import verify_paths
from harbour_frames import latency_rows
from opening_retry import clock_samples
from route_pair import validate


def records(frames, clocks, *, control=False):
    verify_paths(frames, 'combo')
    totals = {}
    for f in frames:
        number = f[0]['frame']
        enabled = int(not control and number // 31 % 2 and number % 5 != 0)
        for r in f:
            if (r['privateBytes'] or r.get('mergeMode') != enabled or
                    not 0 <= r.get('merged', -1) <= r.get('mergeCandidates', -1) <= r['uploads']
                    or r['merged'] > r['passes'] or (not enabled and r['merged'])):
                raise ValueError('inconsistent merge schedule or counts')
        totals[number] = (sum(r['mergeCandidates'] for r in f), sum(r['merged'] for r in f))
    for row in ordinary_rows(frames, clocks, False):
        row['candidates'], row['merged'] = totals[row['frame']]
        # The original recorder counts before rewriting deferred commands.
        row['replayed'] = row['passes'] - row['merged']
        yield row


def window(label, rows):
    yield f'{label} ordinary={len(rows)}'
    for mode in (0, 1):
        group = [r for r in rows if r['block'] % 2 == mode]
        if not group:
            yield 'missing arm'
            return
        active = sum(bool(r['merged']) for r in group)
        yield (f'  mode={mode} n={len(group)} active={active} total={sum(r["merged"] for r in group)} '
               + ' '.join(f'{k}={mean(r[k] for r in group):.3f}' for k in
                          ('candidates','merged','passes','replayed','gpu','cpu')))
    if not active:
        yield 'no merges, suppress timing comparison'
        return
    for equal, limit in ((False,False), (True,False), (True,True)):
        pairs = comparable(rows, equal, limit)
        hits = sum(bool(b['merged']) for a,b in pairs)
        prefix = f'  equal={equal} limitPasses={limit} pairs={len(pairs)} active={hits}'
        if hits < 30:
            yield prefix+' insufficient'
            continue
        deltas = [b['gpu']-a['gpu'] for a,b in pairs]
        votes = defaultdict(list)
        for a,b in pairs:
            votes[b['block']].append(b['gpu']-a['gpu'])
        yield (prefix + f' wins={sum(d < 0 for d in deltas)} meanGPU={mean(deltas):+.3f} '
               + ' '.join(f'{k}={median(b[k]-a[k] for a,b in pairs):+.3f}' for k in
                          ('gpu','gpu3','cpu','interval','merged','passes','replayed')))
        yield f'  faster blocks={sum(median(v)<0 for v in votes.values())}/{len(votes)}'
        for direction in (-1,1):
            subset = [b['gpu']-a['gpu'] for a,b in pairs if b['block']-a['block']==direction]
            if subset:
                yield f'  trial offset {direction:+d} n={len(subset)} GPU={median(subset):+.3f}'


def report(folder, sensors, missing=None):
    gaps = latency_rows((folder/'latency.txt').read_text())[0]
    log = (folder/'cost.log').read_text()
    frames = verified_frames(log, gaps[0][0], gaps[-1][1], missing)
    _, times, _ = validate((sensors/'selection.log').read_text(), True)
    if times[0]-gaps[0][0] < 15e9 or times[-1] > gaps[-1][1]:
        raise ValueError('incomplete route')
    rows = list(records(frames, list(clock_samples(sensors))))
    for label, start, end in [('dock',gaps[0][0],times[0]),('leg1',*times[:2]),('leg2',*times[2:])]:
        yield from window(label,[r for r in rows if start <= r['start'] and r['end'] <= end])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('sensors', type=Path)
    parser.add_argument('--missing-serial', type=int)
    args = parser.parse_args()
    print(*report(args.folder,args.sensors,args.missing_serial),sep='\n')
