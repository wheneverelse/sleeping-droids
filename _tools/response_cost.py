"""I-091. Locate first movement stalls and verify temporary command CPU moves."""
import argparse
from collections import Counter
from pathlib import Path
from statistics import median

from fixed_cost import verify
from gpu_seven import verified_window
from harbour_frames import latency_rows
from opening_retry import clock_samples
from route_pair import validate
from route_placement import placement
from route_trial import SECOND


def journal(log,mode):
    ticks={}
    actions={}
    threads=set()
    active=None
    for line in log.splitlines():
        prefix,tag,data=line.partition('HarbourPlace: ')
        if not tag:
            continue
        threads.add(tuple(prefix.split()[-3:-1]))
        r={k:int(v) for k,v in (item.split('=') for item in data.split())}
        if 'tick' in r:
            f=r['tick']
            if r['mode']!=mode or not 0<=r['core']<=7 or f in ticks:
                raise ValueError('bad tick or wrong mode')
            ticks[f]=r
        elif 'begin' in r or 'shadow' in r:
            f=r.get('begin',r.get('shadow'))
            if (active is not None or f in actions or ('shadow' in r)!=(mode==4) or
                    (mode!=4 and (r['to'] not in (6,7) or r['cost']<=0))):
                raise ValueError('bad response')
            if actions and f-max(actions)<32:
                raise ValueError('missing cooldown')
            for n in (f-1,f):
                t=ticks.get(n)
                if not t or t['core']>=6 or not 33500000<=t['wall']<=45000000 or not 27000000<=t['cpu']<=t['wall']+100000:
                    raise ValueError('missing trigger evidence')
            actions[f]=r
            if mode!=4:
                active=f
        elif 'end' in r:
            if active is None or r['ok']!=1 or r['end']!=active+(8 if mode==3 else 0):
                raise ValueError('mask restore failed or wrong hold duration')
            active=None
        else:
            raise ValueError('failed placement or unexpected event')
    if len(threads)!=1 or not ticks or active is not None:
        raise ValueError('missing ticks, multiple threads or incomplete restore')
    return threads.pop(),ticks,actions


def timing(frames):
    for prev,f in zip(frames,frames[1:]):
        if prev[-1]['serial']+1!=f[0]['serial']:
            continue
        a,b=prev[-1],f[-1]
        yield dict(frame=b['frame'],end=b['issue'],cpu=(b['issueCpu']-a['issueCpu'])/1e6,
                   interval=(b['issue']-a['issue'])/1e6,gpu=sum(r['ns'] for r in f)/1e6,
                   draws=sum(r['draws'] for r in f))


def stats(rows):
    if not rows:
        return 'empty'
    return f'n={len(rows)} '+ ' '.join(f'{k}={median(r[k] for r in rows):.2f}' for k in ('interval','cpu','gpu','draws'))


def readiness(gaps):
    # SurfaceFlinger times refer to the next buffer, relative to the last present.
    # A buffer ready by the budget can still miss the compositor latch.
    known=[z-x for x,y,z in gaps if z is not None]
    over=sum(delta*30>SECOND for delta in known)
    return f'ready_over_budget={over}/{len(known)} unknown={len(gaps)-len(known)}'


def report(folder,sensors,mode=None,missing=None):
    gaps=latency_rows((folder/'latency.txt').read_text())[0]
    start,end=gaps[0][0],gaps[-1][1]
    log=(folder/'cost.log').read_text()
    frames=verified_window(log,start,end,missing)
    rows=list(timing(frames))
    selection=(sensors/'selection.log').read_text()
    _,times,_=validate(selection,True)
    if times[0]-start<15*SECOND or times[-1]>end:
        raise ValueError('incomplete route')
    clocks=list(clock_samples(sensors))
    shift=clocks[0][0]-float((sensors/'clock.txt').read_text().split()[0])*SECOND
    cpu=placement(sensors,shift)
    ticks,actions={},{}
    if mode is not None:
        verify(frames,False)
        thread,ticks,actions=journal(selection,mode)
        if {tuple(s.split('HarbourGPU:')[0].split()[-3:-1]) for s in log.splitlines()
                if 'HarbourGPU: serial=' in s}!={thread}:
            raise ValueError('wrong command thread')
        if any(r['frame'] not in ticks for r in rows):
            raise ValueError('incomplete closing tick stream')
        yield f'mode={mode} full journal events={len(actions)} restores verified'
    for label,a,b in [('dock',start,times[0]),('leg1',*times[:2]),('leg2',*times[2:]),('route',start,end)]:
        rr=[r for r in rows if a<=r['end']<b]
        gg=[(x,y,z) for x,y,z in gaps if a<=x<b and y-x>50e6]
        late=[(z-x)/1e6 for x,y,z in gg if z is not None]
        hosts=Counter(ticks[r['frame']]['core'] for r in rr) if ticks else {}
        yield (f'{label} {stats(rr)} gaps={len(gg)} ready_after_ms={median(late) if late else None} '
               f'{readiness(gg)} events={sum(r["frame"] in actions for r in rr)} cores={dict(hosts)}')
    first=next((x for x,y,z in gaps if x>=times[0] and y-x>50e6),None)
    if first:
        yield f'first movement gap at {(first-start)/SECOND:.3f}s'
        for i in range(-6,4):
            lo=first+i*SECOND/4
            def keep(t):
                return lo<=t<lo+SECOND/4
            yield (f'{i/4:+.2f}s CPU={[v[1] for v in cpu if keep(v[0])]} '
                   f'MHz={[int(v) for t,v in clocks if keep(t)]} '+stats([r for r in rows if keep(r['end'])]))
    mapped={r['frame']:r for r in rows}
    for f,r in actions.items():
        if f not in mapped:
            continue
        follow=[mapped[n] for n in range(f+1,f+9) if n in mapped]
        fast=sum(ticks[u['frame']]['core']>=6 for u in follow)
        yield (f'event={f} t={(mapped[f]["end"]-start)/SECOND:.3f}s cost_us={r.get("cost",0)/1000:.1f} '
               f'next8 fast={fast} '+stats(follow))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('sensors',type=Path)
    p.add_argument('--mode',type=int,choices=(2,3,4))
    p.add_argument('--missing',type=int)
    print(*report(**vars(p.parse_args())),sep='\n')
