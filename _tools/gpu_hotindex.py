"""I-064 Compare adjacent on/off blocks for the two frequent upload groups."""
import argparse
from pathlib import Path
from statistics import median, mean

from gpu_depth8 import steady_clock
from gpu_matrix import verified_frames
from harbour_frames import latency_rows
from opening_retry import clock_samples
from route_memory import verify
from route_pair import validate


READY = ('readyCandidates','readyDraws','readyKept')


def validate_ready(row):
    if not all(k in row for k in READY):
        raise ValueError('missing readiness counters')
    if not 0 <= row['readyKept'] <= row['readyDraws'] <= row['direct'] <= row['readyCandidates']:
        raise ValueError('inconsistent readiness counters')


def records(frames, clocks, ready=False):
    if ready:
        for f in frames:
            for r in f:
                validate_ready(r)
    if any(r['indexMode'] != r['frame']//31%2 or
           (not r['indexMode'] and r['privateBytes']) for f in frames for r in f):
        raise ValueError('schedule mismatch or unexpected private bytes')
    for mode in (0,1):
        verify([f for f in frames if f[0]['frame']//31%2==mode],
               'base',private_index=bool(mode))
    yield from ordinary_rows(frames, clocks, ready)


def ordinary_rows(frames, clocks, ready, block_size=31):
    for prev,f in zip(frames,frames[1:]):
        frame=f[0]['frame']
        if (len(f)!=3 or frame%5==0 or frame%block_size<2 or
                f[0]['serial']!=prev[-1]['serial']+1):
            continue
        t=prev[-1]['issue']
        end=f[-1]['issue']
        row=dict(block=frame//block_size,frame=frame,start=t,end=end,draws=tuple(r['draws'] for r in f),
                 mhz=steady_clock(clocks,t,end) if clocks else None,
                 cpu=(f[-1]['issueCpu']-prev[-1]['issueCpu'])/1e6,
                 interval=(end-t)/1e6,gpu=sum(r['ns'] for r in f)/1e6)
        for key in ('direct','privateBytes','uploads','passes','breaks','bytes'):
            row[key]=sum(r[key] for r in f)
        if ready:
            for key in READY:
                row[key]=sum(r[key] for r in f)
        for j,r in enumerate(f,1):
            row[f'gpu{j}']=r['ns']/1e6
            row[f'passes{j}']=r['passes']
        yield row


def match(rows, equal=False):
    choices=[]
    for a in rows:
        if a['block']%2:
            continue
        for b in rows:
            if abs(a['block']-b['block'])!=1:
                continue
            if equal and (not a['mhz'] or a['mhz']!=b['mhz']):
                continue
            distance=max(abs(x-y) for x,y in zip(a['draws'],b['draws']))
            if distance<=10:
                choices.append((distance,abs(a['frame']-b['frame']),a,b))
    used=set()
    for _,_,a,b in sorted(choices,key=lambda x:x[:2]):
        if a['frame'] not in used and b['frame'] not in used:
            used.update((a['frame'],b['frame']))
            yield a,b


def summarize(label, rows):
    yield f'{label} rows={len(rows)}'
    for mode in (0,1):
        block=[r for r in rows if r['block']%2==mode]
        if not block:
            yield f'missing mode {mode}'
            return
        yield (f'  mode={mode} n={len(block)} '+ ' '.join(
            f'{k}={mean(r[k] for r in block):.3f}' for k in
            ('direct','privateBytes','passes','uploads','breaks','gpu','cpu','interval')))
    if 'readyKept' in rows[0]:
        enabled=[r for r in rows if r['block']%2]
        counts={key:sum(r[key] for r in enabled) for key in (*READY,'direct')}
        yield f'  trial eligibility {counts}'
        if counts['readyDraws']:
            yield f"  pass retained through draw {counts['readyKept']/counts['readyDraws']:.2%}"
    for equal in (False,True):
        if equal and not any(r['mhz'] for r in rows):
            continue
        pairs=list(match(rows,equal))
        prefix=f'  equal={equal} pairs={len(pairs)}'
        if len(pairs)<30:
            yield prefix+' insufficient matches'
            continue
        wins=sum(a['gpu']>b['gpu'] for a,b in pairs)
        if not any(b['direct'] for _,b in pairs):
            raise ValueError('no private copies in matched trial')
        yield prefix+f' GPU wins={wins} median changes '+ ' '.join(
            f'{k}={median(b[k]-a[k] for a,b in pairs):+.3f}' for k in
            ('direct','privateBytes','passes','uploads','breaks','bytes','gpu','cpu','interval'))

        if 'readyKept' in rows[0]:
            fewer=sum(b['passes']<a['passes'] for a,b in pairs)
            both=sum(b['passes']<a['passes'] and b['gpu']<a['gpu'] for a,b in pairs)
            yield (f'  fewer passes={fewer} fewer passes and less GPU time={both} '
                   f"mean pass delta={mean(b['passes']-a['passes'] for a,b in pairs):+.2f} "
                   f"mean GPU delta ms={mean(b['gpu']-a['gpu'] for a,b in pairs):+.3f}")
        yield '  by submission '+ ' '.join(
            f'{k}={median(b[k]-a[k] for a,b in pairs):+.3f}' for k in
            ('gpu1','gpu2','gpu3','passes1','passes2','passes3'))
        for direction in (-1,1):
            changes=[b['gpu']-a['gpu'] for a,b in pairs if b['block']-a['block']==direction]
            if changes:
                yield f'  trial block offset {direction:+d}, n={len(changes)} median GPU {median(changes):+.3f} ms'


def report(folder,sensors,missing,ready=False):
    gaps=latency_rows((folder/'latency.txt').read_text())[0]
    frames=verified_frames((folder/'cost.log').read_text(),gaps[0][0],gaps[-1][1],missing)
    _,times,_=validate((sensors/'selection.log').read_text(),True)
    if gaps[0][0]>times[0]-8e9 or gaps[-1][1]<times[3]:
        raise ValueError('incomplete movement coverage')
    rows=list(records(frames,list(clock_samples(sensors)),ready))
    for label,start,end in [('dock',gaps[0][0],times[0]),('leg1',*times[:2]),('leg2',*times[2:])]:
        yield from summarize(label,[r for r in rows if start<=r['start'] and r['end']<=end])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('sensors',type=Path,nargs='?')
    parser.add_argument('--missing-serial',type=int)
    parser.add_argument('--ready',action='store_true',help='validate the I-065 readiness probe')
    args=parser.parse_args()
    if args.sensors:
        print(*report(args.folder,args.sensors,args.missing_serial,args.ready),sep='\n')
    else:
        frames=verified_frames(args.folder.read_text(),0,2**63-1,args.missing_serial)
        rows=[r for r in records(frames,[],args.ready) if r['draws'][2]>=2000]
        print(*summarize('opening',rows),sep='\n')
