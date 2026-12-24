"""I-053. Compare adjacent control/trial pairs in the same 30 FPS opening."""
import argparse
from pathlib import Path
from statistics import mean, median

from opening_focus import adjacent, ordinary_pairs, phases, read_capture
from route_trial import SECOND, events


def check(row, enabled=None, plan=1):
    if row.get('retryPlan', 1) != plan:
        raise ValueError('unexpected retry plan')
    if enabled is None:
        enabled = int(row['frame'] % 4 in (1, 2))
    n, busy, blocked = (row.get(k, -1) for k in ('probed','busy','blocked'))
    if (row.get('retryMode') != enabled or not 0 <= blocked <= busy <= n
            or (not enabled and n)):
        raise ValueError('bad retry mode or counts')
    return enabled


def clock_samples(folder):
    offset = events((folder/'selection.log').read_text().splitlines())[0]
    a, uptime, _, b = map(float, (folder/'sync').read_text().split())
    if not 0 <= b-a < SECOND/10:
        raise ValueError('bad clock anchor')
    shift = (a+b)/2 - offset - uptime*SECOND
    for line in (folder/'clock.txt').read_text().splitlines():
        t, _, _, _, gpu = line.split()
        yield float(t)*SECOND + shift, int(gpu)/1e6


def blocks(frames, gaps, plan, clocks=None):
    for label, start, end in phases(gaps)[1]:
        windows = {}
        enabled_rows = 0
        for prev, f in adjacent(frames):
            a, b = prev[-1], f[-1]
            if a['issue'] < start or b['issue'] > end:
                continue
            block, offset = divmod(b['frame'], 20)
            heavy = sum(r['draws'] for r in prev) >= 3000
            active = int(heavy and block % 2 == (plan == 2))
            for r in f:
                check(r, active, plan)
            enabled_rows += active
            if label == 'following':
                continue
            windows.setdefault(block, []).append(dict(
                offset=offset, enabled=active, draws=sum(r['draws'] for r in f),
                interval=b['issue']-a['issue'], cpu=b['issueCpu']-a['issueCpu'],
                gpu=sum(r['ns'] for r in f), lock=sum(r['lockWall'] for r in f),
                request=sum(r['rangeWall'] for r in f), start=a['issue'], end=b['issue']))
        yield f'{label} enabled frames {enabled_rows}'
        if label == 'following':
            continue
        kept = {}
        for block, rows in windows.items():
            if [r['offset'] for r in rows] != list(range(20)):
                continue
            if any(r['enabled'] != (block % 2 == (plan == 2)) for r in rows):
                continue
            kept[block] = rows
        if clocks is not None:
            for mode in (0, 1):
                mhz = [c for rows in kept.values() if rows[0]['enabled'] == mode
                       for t,c in clocks if rows[0]['start'] <= t < rows[-1]['end']]
                if len(mhz) < 10:
                    raise ValueError('insufficient clock samples')
                yield f'mode={mode} GPU MHz mean={mean(mhz):.1f} median={median(mhz):g} n={len(mhz)}'
        for skip in (0, 3):
            totals = [[], []]
            for block, rows in kept.items():
                totals[rows[0]['enabled']].extend(rows[skip:])
            if min(map(len, totals)) < 3*(20-skip):
                raise ValueError('too few complete blocks')
            for mode, rows in enumerate(totals):
                yield (f'skip={skip} mode={mode} frames={len(rows)} '
                       f'draws={mean(r["draws"] for r in rows):.1f} '
                       + ' '.join(f'{k}={mean(r[k] for r in rows)/1e6:.3f}'
                                  for k in ('interval','cpu','gpu','lock','request')))
            changes = []
            for block, left in kept.items():
                if block%2 or block+1 not in kept:
                    continue
                right = kept[block+1]
                delta = mean(r['interval'] for r in right[skip:])-mean(r['interval'] for r in left[skip:])
                changes.append((-delta if left[0]['enabled'] else delta)/1e6)
            if len(changes) < 3:
                raise ValueError('too few whole block pairs')
            yield f'skip={skip} paired change ms ' + ' '.join(f'{v:+.3f}' for v in changes)


def summarize(frames, gaps):
    for label, start, end in phases(gaps)[1]:
        data = {}
        for prev, f in ordinary_pairs(frames, start, end):
            a, b = prev[-1], f[-1]
            for r in f:
                check(r)
            data[b['frame']] = dict(
                number=b['frame'], mode=b['retryMode'],
                previous_probe=bool(a['frame']%5 == 0 and a['draws']>=2000), draws=[r['draws'] for r in f],
                cpu=b['issueCpu']-a['issueCpu'], interval=b['issue']-a['issue'],
                gpu=sum(r['ns'] for r in f), lock=sum(r['lockWall'] for r in f),
                request=sum(r['rangeWall'] for r in f),
                second=f[1]['issue']-f[0]['issue'], lock2=f[1]['lockWall'],
                **{k:sum(r[k] for r in f) for k in ('probed','busy','blocked')})
        pairs = []
        for n, left in data.items():
            if n%2 or n+1 not in data:
                continue
            right = data[n+1]
            if any(abs(x-y)>10 for x,y in zip(left['draws'],right['draws'])):
                continue
            pairs.append((right,left) if left['mode'] else (left,right))
        if len(pairs) < 20:
            raise ValueError('insufficient adjacent matches')
        probes, busy, blocks = (sum(t[k] for _,t in pairs) for k in ('probed','busy','blocked'))
        if not probes or not busy:
            raise ValueError('missing contention evidence')
        yield f'{label} probed={probes} busy={busy} retried={busy-blocks} blocked={blocks}'
        groups = [('all', pairs),
                  ('control first', [(a,b) for a,b in pairs if a['number']%4 == 0]),
                  ('trial first', [(a,b) for a,b in pairs if a['number']%4 == 3]),
                  ('no prior probe', [(a,b) for a,b in pairs
                                      if not a['previous_probe'] and not b['previous_probe']])]
        for name, group in groups:
            if not group:
                raise ValueError('missing order')
            yield f'{name} {len(group)} pairs, median change ms ' + ' '.join(
                f'{k}={median(t[k]-c[k] for c,t in group)/1e6:+.3f}'
                for k in ('lock2','second','lock','request','cpu','gpu','interval'))
            if name == 'all':
                deltas = [t['interval']-c['interval'] for c,t in group]
                yield (f'interval mean change {mean(deltas)/1e6:+.3f} ms, '
                       f'{sum(d < 0 for d in deltas)}/{len(deltas)} faster')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--missing-serial', type=int)
    parser.add_argument('--plan', type=int, choices=(1, 2, 3), default=1)
    parser.add_argument('--sensors', type=Path, help='sensor folder for block comparisons')
    args = parser.parse_args()
    frames, gaps, _ = read_capture(args.folder, args.missing_serial)
    clocks = list(clock_samples(args.sensors)) if args.sensors else None
    report = summarize(frames, gaps) if args.plan == 1 else blocks(frames, gaps, args.plan, clocks)
    print(*report, sep='\n')
