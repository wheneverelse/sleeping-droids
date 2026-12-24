"""I-083. Associate CPU placement samples with issue intervals on the dock route."""
import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from gpu_dip import stall_context
from gpu_seven import verified_window
from harbour_frames import latency_rows
from opening_retry import clock_samples
from route_pair import validate
from route_trial import SECOND


def placement(folder, shift):
    allowed = folder/'allowed.txt'
    masks = {}
    if allowed.exists():
        for line in allowed.read_text().splitlines():
            t, mask = line.split()
            if t in masks:
                raise ValueError('duplicate allowed CPU sample')
            masks[t] = mask
    result = []
    for line in (folder/'command.txt').read_text().splitlines():
        t,cpu,ticks = line.split()
        stamp = float(t)*SECOND+shift
        if result and (stamp <= result[-1][0] or int(ticks) < result[-1][3]):
            raise ValueError('invalid thread sampling order')
        if not 0 <= int(cpu) <= 7:
            raise ValueError('unexpected Odin CPU')
        if allowed.exists() and t not in masks:
            raise ValueError('missing allowed CPU sample')
        result.append((stamp,int(cpu),masks.pop(t,'unknown'),int(ticks)))
    if masks or not result:
        raise ValueError('incomplete thread samples')
    return result


def bracket(samples, start, end):
    i = bisect_right(samples,(start,float('inf')))-1
    if i < 0 or i+1 >= len(samples):
        return 'unknown'
    a,b = samples[i:i+2]
    if end > b[0] or b[0]-a[0] > 400_000_000:
        return 'unknown'
    if (a[1]>=6) != (b[1]>=6):
        return 'transition'
    return '6-7' if a[1]>=6 else '0-5'


def report(folder, sensors, missing=None):
    gaps = latency_rows((folder/'latency.txt').read_text())[0]
    start,end = gaps[0][0],gaps[-1][1]
    frames = verified_window((folder/'cost.log').read_text(),start,end,missing)
    _, times, _ = validate((sensors/'selection.log').read_text(),True)
    if times[0]-start < 15*SECOND or times[-1] > end:
        raise ValueError('short route')
    clocks = list(clock_samples(sensors))
    shift = clocks[0][0]-float((sensors/'clock.txt').read_text().split()[0])*SECOND
    samples = placement(sensors,shift)
    for name,lo,hi in [('dock',start,times[0]),('leg1',*times[:2]),('leg2',*times[2:])]:
        section = [s for s in samples if lo<=s[0]<hi]
        if not section:
            raise ValueError('no placement samples')
        yield f'{name} lastCPU={dict(Counter(s[1] for s in section))} allowed={dict(Counter(s[2] for s in section))}'
        groups = defaultdict(list)
        for prev,cur in zip(frames,frames[1:]):
            a,b = prev[-1],cur[-1]
            if (len(cur)!=3 or cur[0]['serial']!=a['serial']+1 or b['frame']%5==0 or
                    a['issue']<lo or b['issue']>hi):
                continue
            key = bracket(samples,a['issue'],b['issue'])
            groups[key].append(((b['issueCpu']-a['issueCpu'])/1e6,
                                (b['issue']-a['issue'])/1e6,
                                sum(r['draws'] for r in cur),sum(r['ns'] for r in cur)/1e6))
        for label,rows in sorted(groups.items()):
            yield f'  cores={label} n={len(rows)} ' + ' '.join(
                f'{k}={median(v):.3f}' for k,v in zip(('cpu_ms','issue_ms','draws','gpu_ms'),zip(*rows)))
    yield from stall_context(sensors,gaps,clocks,frames)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('sensors',type=Path)
    p.add_argument('--missing-serial',type=int)
    args = p.parse_args()
    print(*report(args.folder,args.sensors,args.missing_serial),sep='\n')
