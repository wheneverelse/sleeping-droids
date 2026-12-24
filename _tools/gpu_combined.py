"""I-066. Cross colour resolves with private indices on synchronized bindings."""
from collections import defaultdict
from pathlib import Path
import argparse
from statistics import median, mean

from gpu_hotindex import ordinary_rows, validate_ready
from gpu_matrix import verified_frames
from harbour_frames import latency_rows
from opening_retry import clock_samples
from route_memory import verify
from route_pair import validate

MODES = ('base', 'index', 'colour', 'both')
CONTRASTS = (('base','colour'), ('base','index'), ('base','both'),
             ('colour','both'), ('index','both'))


def classify(frames):
    groups = defaultdict(list)
    modes = {}
    since = 0
    last = None
    for f in frames:
        frame = f[0]['frame']
        colour = f[0]['rgbaMode']
        index = frame//31%2
        if colour not in (0,1) or any(r['rgbaMode'] != colour or r['indexMode'] != index
                                      or (not index and r['privateBytes']) for r in f):
            raise ValueError('unexpected mode or private bytes')
        for r in f:
            validate_ready(r)
        name = MODES[2*colour + index]
        groups[name].append(f)
        if colour != last:
            since = frame
            last = colour
        if frame-since >= 2:
            modes[frame] = (name, sum(r['rgba'] for r in f))
    for n,name in enumerate(MODES):
        if not groups[name]:
            raise ValueError('missing mode ' + name)
        verify(groups[name], 'base', private_index=bool(n%2), rgba_override=n//2)
    return modes


def pairs(rows, left, right, equal):
    choices=[]
    for a in rows[left]:
        for b in rows[right]:
            if equal and (not a['mhz'] or a['mhz'] != b['mhz']):
                continue
            distance = abs(a['end']-b['end'])
            difference = max(abs(x-y) for x,y in zip(a['draws'],b['draws'],strict=True))
            if distance <= 2_300_000_000 and difference <= 10:
                choices.append((difference,distance,a,b))
    used=set()
    for _,_,a,b in sorted(choices,key=lambda x:x[:2]):
        if a['frame'] not in used and b['frame'] not in used:
            used.update((a['frame'],b['frame']))
            yield a,b


def compare(rows, left, right, equal):
    matched=list(pairs(rows,left,right,equal))
    label=f'{right} minus {left} equal={equal} n={len(matched)}'
    if len(matched)<30:
        return label+' insufficient'
    delta=[b['gpu']-a['gpu'] for a,b in matched]
    order=[]
    for first in (True,False):
        group=[b['gpu']-a['gpu'] for a,b in matched if (a['frame']<b['frame'])==first]
        order.append(f'{len(group)}/{median(group):+.3f}' if group else 'none')
    return (label+f' wins={sum(x<0 for x in delta)} meanGPU={mean(delta):+.3f} '+
            ' '.join(f'{k}={median(b[k]-a[k] for a,b in matched):+.3f}'
                     for k in ('gpu','gpu2','gpu3','cpu','interval','passes'))+
            ' controlFirst/trialFirst '+' '.join(order))


def report(folder,sensors,missing=None,first_leg_only=False):
    gaps=latency_rows((folder/'latency.txt').read_text())[0]
    log=(folder/'cost.log').read_text()
    frames=verified_frames(log,gaps[0][0],gaps[-1][1],missing)
    _,times,_=validate((sensors/'selection.log').read_text(),True)
    if times[0]-gaps[0][0]<28e9 or times[1 if first_leg_only else 3]>gaps[-1][1]:
        raise ValueError('incomplete presentation window')
    modes=classify(frames)
    clocks=list(clock_samples(sensors))
    rows=defaultdict(list)
    for r in ordinary_rows(frames,clocks,True):
        if r['end']>times[0] or r['frame'] not in modes:
            continue
        name,r['rgba']=modes[r['frame']]
        rows[name].append(r)
    for name in MODES:
        group=rows[name]
        if len(group)<30 or not any(r['mhz'] for r in group):
            raise ValueError('short window or missing clocks for '+name)
        if name in ('colour','both') and not all(r['rgba'] for r in group):
            raise ValueError('inactive colour path')
        if name in ('index','both') and not any(r['direct'] for r in group):
            raise ValueError('inactive private indices')
        yield f'{name} n={len(group)} '+' '.join(
            f'{k}={mean(r[k] for r in group):.3f}' for k in ('gpu','cpu','passes','direct','rgba'))
    for equal in (False,True):
        for left,right in CONTRASTS:
            yield compare(rows,left,right,equal)
    if first_leg_only:
        yield 'Second movement leg excluded by request'
    for i in ((0,) if first_leg_only else (0,2)):
        selected=[f for f in frames if times[i]<=f[0]['issue'] and f[-1]['issue']<=times[i+1]]
        if not selected or not all(r['rgbaMode'] for f in selected for r in f):
            raise ValueError('expected colour throughout movement')
        durations=[b-a for a,b,_ in gaps if times[i]<=a and b<=times[i+1]]
        if sum(durations)<0.9*(times[i+1]-times[i]):
            raise ValueError('short moving window')
        yield (f'leg {1+i//2} fps={1e9/mean(durations):.2f} max ms={max(durations)/1e6:.3f} '
               f'mean colour resolves={mean(sum(r["rgba"] for r in f) for f in selected):.2f}')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('sensors',type=Path)
    parser.add_argument('--missing-serial',type=int)
    parser.add_argument('--first-leg-only',action='store_true',help='exclude incomplete second leg')
    args=parser.parse_args()
    print(*report(args.folder,args.sensors,args.missing_serial,args.first_leg_only),sep='\n')
