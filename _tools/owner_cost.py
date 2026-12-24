"""I-088. Attribute first failed range lock observations to callback stages."""
import argparse
from pathlib import Path
from statistics import median

from gpu_rank9 import opening_prefix
from gpu_seven import verified_window
from poll_cost import samples
from fixed_cost import pairs,partition,rows

GAPS=('gapOne','gapThree','gapSeven','gapLong','gapCross','gapOther')
COUNTERS=('callbacks','invTotal','permTotal','unwatch','changes')


def stage(a,b):
    delta={k:b[k]-a[k] for k in COUNTERS}
    if ('bridged' in a)!=('bridged' in b):
        raise ValueError('changed instrumentation')
    bridged=b.get('bridged',0)-a.get('bridged',0)
    if bridged<0 or min(delta.values())<0:
        raise ValueError('decreasing callback counters')
    hits=b['invHits']+b['permHits']
    elapsed=b['invWait']+b['permWait']
    if (min(b[k] for k in ('invHits','permHits','invWait','permWait'))<0 or
            hits>b['contended'] or elapsed>b['lockNs']):
        raise ValueError('inconsistent owner counts')
    gaps={}
    if any(k in a or k in b for k in GAPS):
        if not all(k in a and k in b and b[k]>=a[k] for k in GAPS):
            raise ValueError('invalid gap counters')
        gaps={k:b[k]-a[k] for k in GAPS}
    return dict(**gaps,bridged=bridged,callbacks=delta['callbacks'],pages=delta['unwatch'],changes=delta['changes'],
                invalid=delta['invTotal']/1e6,permissions=delta['permTotal']/1e6,
                invHits=b['invHits'],permHits=b['permHits'],unknown=b['contended']-hits,
                invWait=b['invWait']/1e6,permWait=b['permWait']/1e6,
                otherWait=(b['lockNs']-elapsed)/1e6,uploads=b['uploads'],bytes=b['bytes'])


def verify_mode(frames,mode):
    for f in frames:
        for r in f:
            if r.get('pollMode')!=mode or (('ownerMode' in r or mode in (7,8))
                                           and r.get('ownerMode')!=mode):
                raise ValueError('runtime and renderer modes must agree')


def load(path,mode,missing=None):
    frames=verified_window(opening_prefix(path.read_text()),0,2**63-1,missing)
    verify_mode(frames,mode)
    groups=list(samples(frames,mode))
    data=[]
    for prev,cur in zip(frames,frames[1:]):
        if len(cur)!=3 or cur[-1]['draws']<2000 or cur[0]['serial']!=prev[-1]['serial']+1:
            continue
        data.append([stage(a,b) for a,b in zip([prev[-1]]+cur,cur)])
    if len(data)!=len(groups) or len(data)<30 or not any(r['callbacks'] for f in data for r in f):
        raise ValueError('insufficient callback data')
    totals=[{k:sum(r[k] for r in f) for k in f[0]} for f in data]
    if mode==8 and not any(r.get(k,0) for k in GAPS for r in totals):
        raise ValueError('missing gap observations')
    if mode==7 and not all('bridged' in r for f in frames for r in f):
        raise ValueError('missing bridge instrumentation')
    if mode!=7 and any(r['bridged'] for r in totals):
        raise ValueError('unexpected gap crossing')
    return frames,data,totals


def report(path,mode,missing=None):
    frames,data,totals=load(path,mode,missing)
    yield f'mode={mode} n={len(data)}'
    for name,g in zip(('second','third','frame'),(list(zip(*data))[1],list(zip(*data))[2],totals)):
        yield name+' median '+' '.join(f'{k}={median(r[k] for r in g):.3f}' for k in g[0])
        yield name+' sums '+' '.join(f'{k}={sum(r[k] for r in g):.3f}' for k in
                                     ('invHits','permHits','unknown','invWait','permWait','otherWait'))


def paired(folder,mode):
    frames,data,totals=load(folder/'edges.log',mode)
    start=frames[0][0]['issue']
    heavy=(r for r in rows(frames,False) if r['draws'][2]>=2000)
    for_frame=[]
    for r,f in zip(heavy,data,strict=True):
        for_frame.append(dict(r,**{'second_'+k:v for k,v in f[1].items()}))
    return partition(for_frame,folder,{'opening':(start,start+30_000_000_000)})['opening']


def compare(control,trial,mode):
    a,b=paired(control,3),paired(trial,mode)
    for strict in (False,True):
        matched=list(pairs(a,b,True,strict))
        title=f'strict={strict} n={len(matched)}'
        if len(matched)<30:
            yield title+' insufficient'
            continue
        fields=('interval','cpu','gpu','second_callbacks','second_changes',
                'second_bridged','second_permissions','second_uploads','second_bytes')
        yield title+' trial minus control medians '+' '.join(
            f'{k}={median(y[k]-x[k] for x,y in matched):+.3f}' for k in fields)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('path',type=Path)
    p.add_argument('mode',type=int,choices=(3,5,6,7,8))
    p.add_argument('--missing',type=int)
    p.add_argument('--control',type=Path)
    args=p.parse_args()
    if args.control and (args.path.name!='edges.log' or args.missing is not None):
        p.error('compare complete edges.log captures only')
    print(*report(args.path,args.mode,args.missing),sep='\n')
    if args.control:
        print(*compare(args.control,args.path.parent,args.mode),sep='\n')
