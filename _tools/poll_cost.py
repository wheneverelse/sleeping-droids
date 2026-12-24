"""I-087. Separate guest waits from scheduling delay on heavy opening frames."""
import argparse
from pathlib import Path
from statistics import median,mean

from fixed_cost import pairs,partition,rows,verify
from gpu_rank9 import opening_prefix
from gpu_seven import verified_window
from opening_jitter import waits


def samples(frames, mode):
    verify(frames,False)
    if any(r.get('pollMode')!=mode for f in frames for r in f):
        raise ValueError('unexpected poll mode')
    for prev,cur in zip(frames,frames[1:]):
        if len(cur)!=3 or cur[-1]['draws']<2000 or cur[0]['serial']!=prev[-1]['serial']+1:
            continue
        frame=[]
        for a,b in zip([prev[-1]]+cur,cur):
            w=waits(a,b)
            if (not 0<=b['sleeps']<=b['misses']
                    or 'queued' not in w or b['sleepUs']<0 or bool(b['sleeps'])!=bool(b['sleepUs'])):
                raise ValueError('invalid poll or scheduler journal')
            wall=(b['issue']-a['issue'])/1e6
            cpu=(b['issueCpu']-a['issueCpu'])/1e6
            lock={}
            if mode>=3:
                if not 0<=b['recovered']<=b['contended'] or (mode!=4 and b['recovered']) or b['lockNs']<0:
                    raise ValueError('invalid contention sample')
                lock=dict(contended=b['contended'],recovered=b['recovered'],lock=b['lockNs']/1e6)
            frame.append(dict(**lock,wall=wall,cpu=cpu,off=wall-cpu,gpu=b['ns']/1e6,
                              **{k:v/1e6 for k,v in w.items()},
                              **{k:b[k] for k in ('memWait','regWait','misses','sleeps','sleepUs')}))
        yield frame


def report(path,mode,missing=None):
    log=opening_prefix(path.read_text())
    frames=verified_window(log,0,2**63-1,missing)
    data=list(samples(frames,mode))
    if len(data)<30:
        raise ValueError('short sample')
    yield f'heavy frames={len(data)} mode={mode}'
    for name,group in zip(('first','second','third'),zip(*data)):
        yield name+' '+' '.join(f'{k}={median(r[k] for r in group):.3f}' for k in group[0])
    totals=[{k:sum(r[k] for r in f) for k in f[0]} for f in data]
    for stat in (mean,median):
        yield stat.__name__+' '+' '.join(f'{k}={stat(r[k] for r in totals):.3f}' for k in totals[0])


def compare(control, trial):
    groups=[]
    for folder,mode in (control,trial):
        frames=verified_window(opening_prefix((folder/'edges.log').read_text()),0,2**63-1,None)
        if len(list(samples(frames,mode)))<30:
            raise ValueError('short sample')
        start=frames[0][0]['issue']
        data=rows(frames,False,('regNs','regCpu','misses'))
        groups.append(partition((r for r in data if r['draws'][2]>=2000),folder,
                                {'opening':(start,start+30_000_000_000)})['opening'])
    for strict in (False,True):
        matched=list(pairs(*groups,True,strict))
        title=f'strict={strict} pairs={len(matched)}'
        if len(matched)<30:
            yield title+' insufficient'
            continue
        yield title+' median trial minus control '+' '.join(
            f'{k}={median(b[k]-a[k] for a,b in matched):+.3f}'
            for k in ('interval','cpu','gpu','regNs','regCpu','misses'))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('path',type=Path)
    p.add_argument('mode',type=int,choices=(0,1,2,3,4,5,6,7,8))
    p.add_argument('--missing',type=int)
    p.add_argument('--control',type=Path)
    p.add_argument('--control-mode',type=int,choices=(0,3),default=0)
    args=p.parse_args()
    if args.control and args.missing is not None:
        p.error('comparison requires complete logs')
    if args.control and args.path.name!='edges.log':
        p.error('comparison requires the route edges.log')
    print(*report(args.path,args.mode,args.missing),sep='\n')
    if args.control:
        print(*compare((args.control,args.control_mode),(args.path.parent,args.mode)),sep='\n')
