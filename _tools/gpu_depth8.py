"""I-055. Verify direct depth use and compare complete 20-frame windows."""
import argparse
from collections import defaultdict
from statistics import mean, median
from bisect import bisect_left
from route_memory import match
from opening_focus import ordinary_pairs
from pathlib import Path
import re

from gpu_loads8 import report, Load
from opening_focus import read_capture, adjacent, phases
from opening_retry import clock_samples


def verify(row, plan):
    mode = int(plan == 3 or (row['frame']//20)%2 == (plan==1))
    if (row.get('depth8Plan') != plan or row.get('depth8On') != mode
            or row.get('depth8Loads',-1) < 0 or (not mode and row['depth8Loads'])):
        raise ValueError('inconsistent direct depth counters')
    return mode


def steady_clock(clocks, start, end):
    """Require matching samples before, during and after the frame."""
    lo = bisect_left(clocks, (start,)) - 1
    hi = bisect_left(clocks, (end,))
    if lo < 0 or hi >= len(clocks) or clocks[hi][0]-clocks[lo][0] > 750_000_000:
        return None
    rates = {c for _,c in clocks[lo:hi+1]}
    if len(rates) == 1 and clocks[lo][1] > 0:
        return clocks[lo][1]


def matched(frames, clocks, start, end):
    groups = defaultdict(lambda: ([], []))
    for prev, f in ordinary_pairs(frames, start, end):
        a,b = prev[-1],f[-1]
        rate = steady_clock(clocks, a['issue'], b['issue'])
        if rate is None:
            continue
        groups[rate][b['depth8On']].append(dict(
            draws=[r['draws'] for r in f], offset=b['issue']-start,
            loads=sum(r['depth8Loads'] for r in f), gpu=sum(r['ns'] for r in f),
            third=b['ns'], cpu=b['issueCpu']-a['issueCpu'], interval=b['issue']-a['issue']))
    for control, trial in groups.values():
        yield from match(control, trial, False)


def summarize_pairs(pairs):
    if not pairs:
        return 'no matched pairs'
    wins = sum(b['gpu'] < a['gpu'] for a,b in pairs)
    active = sum(b['loads'] > 0 for _,b in pairs)
    return (f'{len(pairs)} pairs, GPU wins={wins}, active={active}, median ms '
            + ' '.join(f'{k}={median(b[k]-a[k] for a,b in pairs)/1e6:+.3f}'
                       for k in ('gpu','third','cpu','interval')))


def coverage(seen, dock, loads):
    if dock and not any(seen) and loads:
        return f'No segment 8 depth samples. Submission counters only, {loads} direct loads.'
    if not min(seen) or not loads:
        raise ValueError('missing sampled depth path')
    return f'Segment 8 depth dispatches, buffer {seen[0]}, direct {seen[1]}'


def late_segments(frames, log, start, end):
    """Report only the sampled third submissions in each arm."""
    from gpu_slices import segments
    tagged = {int(i):data for i,data in re.findall(r'\bslices=(\d+) (.+)',log)}
    arms = defaultdict(list)
    for f in frames:
        if len(f)!=3:
            continue
        r = f[-1]
        if r['draws']<2000 or r['frame']%5 or not start<=r['issue']<=end:
            continue
        spans = segments(tagged[r['serial']],r['ns'])
        arms[r['depth8On']].append([s[0] for s in spans[-3:]] + [r['ns']])
    for mode, rows in sorted(arms.items()):
        share = median(sum(r[:3])/r[3] for r in rows)
        means = ' '.join(f'{mean(col)/1e6:.3f}' for col in list(zip(*rows))[:3])
        yield f'mode={mode} sampled={len(rows)} late={share:.2%} segment 7/8/9 mean ms {means}'


def producer_row(row, plan):
    # The loader is always active. Reuse block and pair logic on copies only.
    verify(row, 3)
    result = dict(row, depth8Plan=row.get('zPlan'), depth8On=row.get('zOn'),
                  depth8Loads=row.get('zWrites', -1))
    verify(result, plan)
    return result


def compare(frames, gaps, log, plan, sensors, dock=False, producer=False):
    clocks = list(clock_samples(sensors))
    list(report(frames, log))
    by_serial = {r['serial']:r for f in frames for r in f}
    for r in by_serial.values():
        verify(r, 3 if producer else plan)
    seen = [0,0]
    for serial, data in re.findall(r'\btex8=(\d+) \d+ (.+)',log):
        r = by_serial.get(int(serial))
        if not r:
            continue
        direct = 0
        for token in data.split():
            x = Load(*map(int,token.split(',')))
            if x.fmt != 22:
                continue
            if (x.width,x.height) in ((1200,704),(600,352),(960,960),(768,768)):
                if x.direct != r['depth8On']:
                    raise ValueError('depth fallback or unexpected path')
                seen[x.direct] += 1
                direct += x.direct
        if direct > r['depth8Loads']:
            raise ValueError('depth counters disagree')
    loads = sum(r['depth8Loads'] for r in by_serial.values())
    if producer:
        frames = [[producer_row(r,plan) for r in f] for f in frames]
        writes = sum(r['depth8Loads'] for f in frames for r in f)
        if not loads or not writes or (not dock and not seen[1]):
            raise ValueError('missing direct loader or depth writes')
        yield f'Constant direct loader, {loads} loads, {writes} direct depth writes'
    else:
        yield coverage(seen, dock, loads)
    scenes = [('dock', gaps[0][0], gaps[-1][1])] if dock else phases(gaps)[1]
    for label, start, end in scenes:
        yield label + ' ' + summarize_pairs(list(matched(frames, clocks, start, end)))
        for line in late_segments(frames,log,start,end):
            yield label + ' ' + line
        windows = defaultdict(list)
        for prev, f in adjacent(frames):
            a,b = prev[-1], f[-1]
            if a['issue'] < start or b['issue'] > end:
                continue
            block, offset = divmod(b['frame'],20)
            windows[block].append(dict(offset=offset, enabled=b['depth8On'],
                draws=sum(r['draws'] for r in f), loads=sum(r['depth8Loads'] for r in f),
                interval=b['issue']-a['issue'], cpu=b['issueCpu']-a['issueCpu'],
                gpu=sum(r['ns'] for r in f), third=f[2]['ns'] if len(f)==3 else None,
                start=a['issue'], end=b['issue']))
        kept = {i:rows for i,rows in windows.items() if [r['offset'] for r in rows]==list(range(20))}
        for mode in (0,1):
            groups = [rows for rows in kept.values() if rows[0]['enabled']==mode]
            mhz = [c for rows in groups for t,c in clocks if rows[0]['start']<=t<rows[-1]['end']]
            if len(groups)<2 or not mhz:
                raise ValueError('insufficient whole blocks')
            rows = [r for g in groups for r in g]
            activity = 'writes' if producer else 'loads'
            yield (f'{label} mode={mode} frames={len(rows)} MHz={mean(mhz):.1f} '
                   f'draws={mean(r["draws"] for r in rows):.1f} {activity}={mean(r["loads"] for r in rows):.1f} '
                   + ' '.join(f'{k}={mean(r[k] for r in rows if r[k] is not None)/1e6:.3f}'
                              for k in ('gpu','third','cpu','interval')))
        for key in ('gpu','interval'):
            changes = []
            for block,left in kept.items():
                if block%2 or block+1 not in kept:
                    continue
                right = kept[block+1]
                delta = mean(r[key] for r in right)-mean(r[key] for r in left)
                changes.append((-delta if left[0]['enabled'] else delta)/1e6)
            yield f'{label} {key} adjacent ms ' + ' '.join(f'{v:+.3f}' for v in changes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('sensors', type=Path)
    parser.add_argument('--plan', type=int, required=True, choices=(1,2))
    parser.add_argument('--missing-serial', type=int)
    parser.add_argument('--dock', action='store_true')
    parser.add_argument('--producer', action='store_true')
    args = parser.parse_args()
    print(*compare(*read_capture(args.folder,args.missing_serial),args.plan,args.sensors,args.dock,args.producer),sep='\n')
