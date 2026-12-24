"""I-084. Compare fixed-profile runs before and after removal of memory timers."""
import argparse
from pathlib import Path
from statistics import median

from gpu_depth8 import steady_clock
from gpu_nine import verify_paths
from gpu_seven import verified_window
from harbour_frames import latency_rows
from opening_retry import clock_samples
from route_pair import validate
from route_placement import placement, bracket
from route_trial import SECOND


TIMERS = ('rangeWall','lockWall','uploadWall','validWall','watchWall')


def verify(frames, timed):
    verify_paths(frames,'combo')
    for f in frames:
        for r in f:
            if (r.get('vectorMode') != 3 or r.get('vectorColor') != r['rgba'] or
                    r.get('vectorDepth') != r['zWrites'] or r['privateBytes']):
                raise ValueError('fixed path mismatch')
            if any((k in r) != timed for k in TIMERS):
                raise ValueError('memory timer mismatch')


def rows(frames, timed, counters=()):
    verify(frames, timed)
    for prev,cur in zip(frames,frames[1:]):
        if len(cur)!=3 or prev[-1]['serial']+1 != cur[0]['serial']:
            continue
        a,b = prev[-1],cur[-1]
        result = dict(start=a['issue'],end=b['issue'],draws=tuple(r['draws'] for r in cur),
                      passes=tuple(r['passes'] for r in cur),
                      cpu=(b['issueCpu']-a['issueCpu'])/1e6,
                      interval=(b['issue']-a['issue'])/1e6,
                      gpu=sum(r['ns'] for r in cur)/1e6)
        for k in ('singleCalls','uploads','bytes','breaks',*counters):
            result[k] = sum(r[k] for r in cur)
        for i,(before,r) in enumerate(zip([a]+cur,cur),1):
            result[f'cpu{i}'] = (r['issueCpu']-before['issueCpu'])/1e6
            result[f'gpu{i}'] = r['ns']/1e6
            if timed:
                result[f'watch{i}'] = r['watchWall']/1e6
        if timed:
            for k in TIMERS:
                result[k] = sum(r[k] for r in cur)/1e6
        yield result


def route(folder,sensors,timed,missing=None):
    gaps = latency_rows((folder/'latency.txt').read_text())[0]
    start,end = gaps[0][0],gaps[-1][1]
    frames = verified_window((folder/'cost.log').read_text(),start,end,missing)
    _,times,_ = validate((sensors/'selection.log').read_text(),True)
    if times[0]-start<15*SECOND or times[-1]>end:
        raise ValueError('short route')
    windows = dict(dock=(start,times[0]),leg1=times[:2],leg2=times[2:])
    return partition(rows(frames,timed),sensors,windows)


def partition(records,sensors,windows):
    clocks = list(clock_samples(sensors))
    if not clocks:
        raise ValueError('missing GPU clock samples')
    policy = (sensors/'clock.txt').read_text().splitlines()
    shift = clocks[0][0]-float(policy[0].split()[0])*SECOND
    fast = [(t,int(line.split()[3])/1000) for (t,_),line in zip(clocks,policy,strict=True)]
    samples = placement(sensors,shift)
    result = {k:[] for k in windows}
    for r in records:
        a,b = r['start'],r['end']
        for k,(lo,hi) in windows.items():
            if lo<=a and b<=hi:
                r.update(offset=a-lo,cluster=bracket(samples,a,b),
                         mhz=steady_clock(clocks,a,b),fast=steady_clock(fast,a,b))
                result[k].append(r)
    return result


def pairs(left,right,moving,strict):
    choices = []
    for i,a in enumerate(left):
        for j,b in enumerate(right):
            dt = abs(a['offset']-b['offset'])
            if moving and dt>SECOND/10:
                continue
            if strict and (a['cluster']!='6-7' or b['cluster']!='6-7' or
                           not a['fast'] or a['fast']!=b['fast'] or
                           not a['mhz'] or a['mhz']!=b['mhz']):
                continue
            distance = max(abs(x-y) for x,y in zip(a['draws'],b['draws']))
            if distance<=10:
                choices.append((distance,dt,i,j))
    used_a,used_b = set(),set()
    for _,_,i,j in sorted(choices):
        if i not in used_a and j not in used_b:
            used_a.add(i)
            used_b.add(j)
            yield left[i],right[j]


def report(before,after):
    for name,base in before.items():
        trial=after[name]
        yield f'{name} n={len(base)}/{len(trial)}'
        for group in (base,trial):
            if group:
                yield ' '.join(f'{k}={median(r[k] for r in group):.3f}' for k in (
                    'cpu','cpu1','cpu2','cpu3','gpu','gpu1','gpu2','gpu3','interval',
                    'singleCalls','uploads','bytes','breaks'))
        if base:
            yield ' '.join(f'{k}={median(r[k] for r in base):.3f}' for k in
                           TIMERS+('watch1','watch2','watch3'))
        for strict in (False, True):
            matched=list(pairs(base,trial,name!='dock',strict))
            prefix=f'  strict={strict} pairs={len(matched)}'
            if len(matched)<30:
                yield prefix+' insufficient'
                continue
            yield prefix+f' fasterCPU={sum(b["cpu"]<a["cpu"] for a,b in matched)} '+' '.join(
                f'{k}={median(b[k]-a[k] for a,b in matched):+.3f}' for k in
                ('cpu','cpu1','cpu2','cpu3','gpu','interval','singleCalls','uploads'))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('before','before_sensors','after','after_sensors'):
        p.add_argument(name,type=Path)
    p.add_argument('--missing-after',type=int)
    args=p.parse_args()
    print(*report(route(args.before,args.before_sensors,True),
                  route(args.after,args.after_sensors,False,args.missing_after)),sep='\n')
