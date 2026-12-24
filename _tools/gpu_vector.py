"""I-081. Compare scalar and four-pixel resolve stores at fixed depth settings."""
import argparse
from pathlib import Path
from statistics import mean, median
from collections import defaultdict

from gpu_display import comparable
from gpu_dip import core_windows, stall_context
from gpu_hotindex import ordinary_rows
from gpu_nine import verify_paths
from gpu_seven import verified_window
from harbour_frames import latency_rows
from opening_retry import clock_samples
from route_pair import validate


def records(frames, clocks, mode):
    if mode not in (1,2,3,4,5,6):
        raise ValueError('unknown vector comparison')
    baseline,trial={4:(1,3),5:(2,3),6:(3,7)}.get(mode,(0,mode))
    verify_paths(frames, 'combo')
    totals = {}
    for f in frames:
        n = f[0]['frame']
        expected = trial if n//31 % 2 else baseline
        for r in f:
            if mode==6 and r.get('linearStores') != (r['rgba']+r['zWrites'] if expected==7 else 0):
                raise ValueError('unexpected linear store fallback')
            if (r.get('vectorMode') != expected or r['privateBytes'] or
                    r.get('vectorColor') != (r['rgba'] if expected & 1 else 0) or
                    r.get('vectorDepth') != (r['zWrites'] if expected & 2 else 0)):
                raise ValueError('unexpected vector schedule or scalar fallback')
        totals[n] = {k:sum(r[k] for r in f) for k in ('vectorColor','vectorDepth','rgba','zWrites')}
    for row in ordinary_rows(frames, clocks, False):
        row.update(totals[row['frame']])
        row['testedStores']=(row['vectorDepth'] if mode==4 else row['vectorColor']
                             if mode==5 else row['vectorColor']+row['vectorDepth'])
        yield row


def window(label, rows):
    yield f'{label} ordinary={len(rows)}'
    for mode in (0,1):
        group = [r for r in rows if r['block'] % 2 == mode]
        if not group:
            yield 'insufficient coverage'
            return
        yield f'  trial={mode} n={len(group)} ' + ' '.join(
            f'{k}={mean(r[k] for r in group):.3f}' for k in ('vectorColor','vectorDepth','gpu','cpu'))
    for equal, limit in ((False,False),(True,False),(True,True)):
        pairs = comparable(rows,equal,limit)
        active = [(a,b) for a,b in pairs if b.get('testedStores',b['vectorColor']+b['vectorDepth']) and
                  (a['rgba'],a['zWrites']) == (b['rgba'],b['zWrites'])]
        prefix = f'  equal={equal} matchPasses={limit} pairs={len(pairs)} active={len(active)}'
        if len(active) < 30:
            yield prefix+' insufficient'
            continue
        deltas = [b['gpu']-a['gpu'] for a,b in active]
        blocks = defaultdict(list)
        for (a,b),delta in zip(active,deltas):
            blocks[b['block']].append(delta)
        yield (prefix+f' wins={sum(d<0 for d in deltas)} meanGPU={mean(deltas):+.3f} ' +
               ' '.join(f'{k}={median(b[k]-a[k] for a,b in active):+.3f}'
                        for k in ('gpu','gpu1','gpu2','gpu3','cpu','interval','passes')))
        yield f'  faster blocks={sum(median(v)<0 for v in blocks.values())}/{len(blocks)}'
        for offset in (-1,1):
            group = [b['gpu']-a['gpu'] for a,b in active if b['block']-a['block']==offset]
            if group:
                yield f'  trial offset {offset:+d} n={len(group)} median GPU={median(group):+.3f}'


def prefix(folder, mode, missing=None):
    """Keep the fixed 30 second windows separate, including any short final one."""
    frames = verified_window((folder/'edges.log').read_text(),0,2**63-1,missing)
    clocks = list(clock_samples(folder)) if (folder/'clock.txt').exists() else []
    rows = list(records(frames,clocks,mode))
    origin = frames[0][0]['issue']
    duration = (frames[-1][-1]['issue']-origin)/1e9
    for lo in range(0, int(duration)+1, 30):
        group = [r for r in rows if lo*1e9 <= r['start']-origin and r['end']-origin < (lo+30)*1e9]
        if group:
            yield from window(f'prefix {lo}-{min(duration,lo+30):.1f}s', group)


def report(folder, sensors, mode, missing=None):
    gaps = latency_rows((folder/'latency.txt').read_text())[0]
    frames = verified_window((folder/'cost.log').read_text(), gaps[0][0], gaps[-1][1], missing)
    _,times,_ = validate((sensors/'selection.log').read_text(), True)
    if times[0]-gaps[0][0] < 15e9 or times[-1] > gaps[-1][1]:
        raise ValueError('incomplete route')
    clocks = list(clock_samples(sensors))
    if not clocks:
        raise ValueError('missing clock samples')
    rows = list(records(frames,clocks,mode))
    for name,a,b in [('dock',gaps[0][0],times[0]),('leg1',*times[:2]),('leg2',*times[2:])]:
        yield from window(name,[r for r in rows if a<=r['start'] and r['end']<=b])

    yield from stall_context(sensors,gaps,clocks,frames)
    if (sensors/'load.txt').exists():
        yield from core_windows(sensors,clocks,gaps[0][0],gaps[-1][1],gaps)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('sensors',type=Path,nargs='?',help='omit to analyse edges.log in folder')
    parser.add_argument('--mode',type=int,choices=(1,2,3,4,5,6),default=3)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--missing-serial',type=int)
    group.add_argument('--missing-range',type=int,nargs=2)
    args = parser.parse_args()
    missing = tuple(args.missing_range) if args.missing_range else args.missing_serial
    lines = (report(args.folder,args.sensors,args.mode,missing) if args.sensors
             else prefix(args.folder,args.mode,missing))
    print(*lines,sep='\n')
