"""I-043 and I-044 draw-matched range, batching and page comparisons."""
import argparse
from itertools import groupby
from pathlib import Path
from statistics import median, mean

from direct_matrix import DURATION, TRIM
from gpu_matrix import verified_frames, ordinary
from harbour_frames import latency_rows
from index_trial import match_draws
from issue_timing import samples, validate

ORDER = (0, 1, 2, 1, 2, 1, 0)
PAGE_ORDER = (1, 4, 3, 2, 3, 4, 1)
FIXED = dict(indexMode=0, direct=0, directMode=3, fusedMode=1, rgbaMode=0, rgba=0)


def windows(frames, single=False, pages=False, pair=False):
    if sum((single, pages, pair)) > 1:
        raise ValueError('conflicting sequences')
    if single:
        order, duration = (0, 1, 0, 1, 0), 4_000_000_000
    elif pair:
        order, duration = (1, 4, 1, 4, 1), 4_000_000_000
    elif pages:
        order, duration = PAGE_ORDER, 3_000_000_000
    else:
        order, duration = ORDER, DURATION
    measure_pages = pages or pair
    validate(frames)
    for f in frames:
        mode = f[0].get('rangeMode')
        for r in f:
            if mode not in order or r.get('rangeMode') != mode:
                raise ValueError('mixed range mode')
            if any(r.get(k) != v for k,v in FIXED.items()):
                raise ValueError('unexpected render settings')
            if min(r.get(k, -1) for k in ('singleCalls','singleFast','vertexRanges','savedCalls')) < 0:
                raise ValueError('missing range counts')
            if r['singleFast'] != (r['singleCalls'] if mode else 0):
                raise ValueError('unexpected single-range count')
            if r['savedCalls'] > r['vertexRanges'] or (mode < 2 and r['savedCalls']):
                raise ValueError('unexpected batch count')
            if measure_pages:
                dup = r.get('duplicateBytes', -1)
                fast = r.get('pairsFast', -1)
                if dup < 0 or fast < 0 or (mode != 4 and fast):
                    raise ValueError('invalid page counters')
                if r.get('avoidedBytes') != (dup if mode >= 3 else 0):
                    raise ValueError('inconsistent avoided bytes')
    runs = [(m,list(fs)) for m,fs in groupby(frames, lambda f: f[0]['rangeMode'])]
    if tuple(m for m,_ in runs) != order:
        raise ValueError('unexpected range sequence')
    for i,(mode,run) in enumerate(runs):
        a,b = run[0][0]['issue'], run[-1][-1]['issue']
        if i == 0:
            a = max(a,b-duration)
        if i == len(runs)-1:
            b = min(b,a+duration)
        if abs(b-a-duration) > TRIM:
            raise ValueError('unexpected window duration')
        a,b = a+TRIM,b-TRIM
        kept = [f for f in run if a <= f[0]['issue'] and f[-1]['issue'] <= b]
        # Consecutive closes only, including sampled predecessors.
        rows = [f for f in ordinary(kept) if f is not kept[0]]
        totals = list(samples(kept))
        if len(rows) < 30 or len(rows) != len(totals):
            raise ValueError('insufficient consecutive frames')
        for k in ('imageLoads','wideLoads','fused','singleCalls','vertexRanges'):
            if not all(sum(r[k] for r in f) for f in rows):
                raise ValueError('inactive path ' + k)
        if measure_pages and mode >= 2 and not any(r['savedCalls'] for f in rows for r in f):
            raise ValueError('batching inactive')
        if measure_pages and mode == 4 and not any(r['pairsFast'] for f in rows for r in f):
            raise ValueError('pair path inactive')
        yield mode,a,b,rows,[s[-1] for s in totals]


def analyze(frames,gaps,single=False,pages=False, pair=False):
    modes = []
    lines,groups,costs = [],[],{}
    for mode,a,b,rows,totals in windows(frames,single,pages,pair):
        modes.append(mode)
        groups.append(rows)
        costs.update((id(f),t) for f,t in zip(rows,totals))
        counts = ' '.join(f'{k}={mean(sum(r[k] for r in f) for f in rows):.1f}'
                          for k in ('singleCalls','singleFast','vertexRanges','savedCalls','uploads','breaks'))
        if pages or pair:
            counts += ' ' + ' '.join(
                f'{key}KiB={mean(sum(r[key] for r in f) for f in rows)/1024:.1f}'
                for key in ('bytes','duplicateBytes','avoidedBytes'))
            counts += f" pairsFast={mean(sum(r['pairsFast'] for r in f) for f in rows):.1f}"
        durations = [y-x for x,y,_ in gaps if a <= x and y <= b]
        if not durations:
            raise ValueError('no display intervals in window')
        timing = ' '.join(f'{k}={median(t[k] for t in totals)/1e6:.3f}'
                          for k in ('threadCpu','remainderCpu','gpu'))
        lines.append(f'{mode} n={len(rows)} {counts} {timing} fps={1e9/mean(durations):.2f} '
                     f'long={sum(d>50e6 for d in durations)}')
    def compare(label,base,trial):
        pairs = list(match_draws(base,trial))
        if len(pairs) < 30:
            lines.append(f'{label} insufficient matches ({len(pairs)})')
            return False
        delta = ' '.join(f'{k}={median(costs[id(y)][k]-costs[id(x)][k] for x,y in pairs)/1e6:+.3f}'
                         for k in ('threadCpu','remainderCpu','gpu','interval'))
        if pages or pair:
            def change(key):
                return median(sum(r[key] for r in y) - sum(r[key] for r in x)
                              for x,y in pairs)
            delta += (f" uploadKiB={change('bytes')/1024:+.1f}"
                      f" uploads={change('uploads'):+.1f} breaks={change('breaks'):+.1f}")
        lines.append(f'{label} {len(pairs)} pairs {delta}')
        return True
    for i in range(len(groups)-1):
        a,b = sorted((i,i+1),key=lambda j: modes[j])
        compare(f'w{b+1}-w{a+1}',groups[a],groups[b])
    def pool(k):
        return [f for mode,g in zip(modes,groups) if mode==k for f in g]
    comparisons = [(m-1,m) for m in sorted(set(modes)) if m-1 in modes]
    if pages:
        comparisons.extend([(1,3),(1,4)])
    if pair:
        comparisons = [(1,4)]
    for base,trial in comparisons:
        control, candidate = pool(base), pool(trial)
        compare(f'mode {trial}-{base}', control, candidate)
        if pages or pair:
            # Greedy draw matching is order dependent. Never silently pick
            # whichever direction produces the larger apparent improvement.
            compare(f'reverse {trial}-{base}', control[::-1], candidate[::-1])
    return '\n'.join(lines)


def report(folder,single=False,pages=False, pair=False):
    gaps = latency_rows((folder/'latency.txt').read_text())[0]
    if not gaps:
        raise ValueError('no display intervals')
    frames = verified_frames((folder/'cost.log').read_text(),gaps[0][0],gaps[-1][1])
    return analyze(frames,gaps,single,pages,pair)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    sequence = parser.add_mutually_exclusive_group()
    sequence.add_argument('--single',action='store_true',help='five four-second 0/1 windows')
    sequence.add_argument('--pages',action='store_true',help='seven three-second page windows')
    sequence.add_argument('--pair',action='store_true',help='five four-second 1/4 windows')
    args = parser.parse_args()
    print(report(args.folder,args.single,args.pages,args.pair))
