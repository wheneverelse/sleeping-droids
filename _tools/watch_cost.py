"""I-085. Compare two processes with fixed physical write notification widths."""
import argparse
from pathlib import Path
from statistics import mean, median

from fixed_cost import pairs, partition, rows
from gpu_seven import verified_window
from gpu_rank9 import opening_prefix
from harbour_frames import latency_rows
from route_pair import validate
from route_trial import SECOND

COUNTERS = ('watchCalls','watchPages','watchExtra','watchEvents')
FIELDS = (*COUNTERS,'uploads','bytes','cpu','cpu2','cpu3','gpu','interval')


def check(frames,width):
    if width not in (0,2,4):
        raise ValueError('unsupported width')
    activity = 0
    for f in frames:
        for r in f:
            if r.get('watchWidth') != width or any(r.get(k,-1)<0 for k in COUNTERS):
                raise ValueError('missing or inconsistent watch journal')
            calls,pages,extra,_ = (r[k] for k in COUNTERS)
            if (calls > pages or bool(calls)!=bool(pages) or extra>pages or
                    (width==0 and extra) or (width and extra>calls*2*(width-1))):
                raise ValueError('invalid write notification counts')
            activity += extra if width else calls
    if not activity:
        raise ValueError('no write notification activity')


def read(folder, sensors, width, missing=None, opening=False):
    if opening:
        log=opening_prefix((sensors/'edges.log').read_text())
        frames=verified_window(log,0,2**63-1,missing)
        start=frames[0][0]['issue']
        windows={'opening':(start,start+30*SECOND)}
    else:
        gaps=latency_rows((folder/'latency.txt').read_text())[0]
        start,end=gaps[0][0],gaps[-1][1]
        frames=verified_window((folder/'cost.log').read_text(),start,end,missing)
        _,times,_=validate((sensors/'selection.log').read_text(),True)
        if times[0]-start<15*SECOND or times[-1]>end:
            raise ValueError('short route')
        windows=dict(dock=(start,times[0]),leg1=times[:2],leg2=times[2:])
    check(frames,width)
    data=rows(frames,False,COUNTERS)
    if opening:
        data=(r for r in data if r['draws'][2]>=2000)
    return partition(data,sensors,windows)


def report(control, trial):
    for name,left in control.items():
        right=trial[name]
        yield f'{name} n={len(left)}/{len(right)}'
        for label,group in [('control',left),('trial',right)]:
            if not group:
                raise ValueError('empty window')
            yield f'  {label} mean '+' '.join(f'{k}={mean(r[k] for r in group):.3f}' for k in FIELDS)
        for strict in (False,True):
            matched=list(pairs(left,right,name!='dock',strict))
            prefix=f'  strict={strict} pairs={len(matched)}'
            if len(matched)<30:
                yield prefix+' insufficient'
                continue
            yield prefix+f' fasterCPU={sum(b["cpu"]<a["cpu"] for a,b in matched)} median '+' '.join(
                f'{k}={median(b[k]-a[k] for a,b in matched):+.3f}' for k in FIELDS)
            yield '  mean '+' '.join(f'{k}={mean(b[k]-a[k] for a,b in matched):+.3f}' for k in FIELDS)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('control','control_sensors','trial','trial_sensors'):
        p.add_argument(name,type=Path)
    p.add_argument('--width',type=int,choices=(2,4),default=4)
    p.add_argument('--opening',action='store_true',help='use only first 30 seconds of each prefix')
    p.add_argument('--missing-control',type=int)
    p.add_argument('--missing-trial',type=int)
    args=p.parse_args()
    print(*report(read(args.control,args.control_sensors,0,args.missing_control,args.opening),
                  read(args.trial,args.trial_sensors,args.width,args.missing_trial,args.opening)),sep='\n')
