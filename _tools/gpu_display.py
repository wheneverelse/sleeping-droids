"""I-067. Compare the direct 720p display texture with the usual staging copy."""
import argparse
from pathlib import Path
from statistics import median, mean

from gpu_hotindex import ordinary_rows, match
from gpu_matrix import verified_frames
from harbour_frames import latency_rows
from opening_retry import clock_samples
from route_memory import verify
from route_pair import validate


def records(frames, clocks, screen=False):
    verify(frames,'base',rgba_override=1)
    loads={}
    for f in frames:
        frame=f[0]['frame']
        enabled=frame//31%2
        mode,count=('screenMode','screenWrites') if screen else ('displayMode','displayLoads')
        if screen and any(r.get('displayMode')!=1 or r.get('displayLoads') not in (0,1) for r in f):
            raise ValueError('unexpected display loader state')
        if any(r.get(mode)!=enabled or not 0<=r.get(count,-1)<=enabled
               or r['privateBytes'] for r in f):
            raise ValueError('unexpected display mode or counts')
        loads[frame]=sum(r[count] for r in f)
        if screen and len(f)==3 and sum(r['displayLoads'] for r in f)!=1:
            raise ValueError('expected one fixed display load')
    for row in ordinary_rows(frames,clocks,False):
        row['display']=loads[row['frame']]
        yield row


def comparable(rows, equal, match_passes):
    # This loader is after the draws. Unlike the private index path, it
    # should not remove render passes. Match on pass counts as a sensitivity check.
    if not match_passes:
        return list(match(rows,equal))
    restricted=[]
    for r in rows:
        counts = tuple(r[f'passes{i}'] for i in (1,2,3))
        restricted.append(dict(r,draws=r['draws']+counts))
    return list(match(restricted,equal))


def window(label,rows):
    yield f'{label} ordinary={len(rows)}'
    for mode in (0,1):
        selected=[r for r in rows if r['block']%2==mode]
        if not selected:
            raise ValueError('missing arm')
        if mode and not any(r['display'] for r in selected):
            raise ValueError('no eligible display operations')
        yield (f'  mode={mode} n={len(selected)} active={sum(bool(r["display"]) for r in selected)} '
               f'loads={sum(r["display"] for r in selected)} median GPU={median(r["gpu"] for r in selected):.3f}')
    for equal,limit in ((False,False),(True,False),(False,True),(True,True)):
        pairs=comparable(rows,equal,limit)
        prefix=f'  equal={equal} matchPasses={limit} pairs={len(pairs)}'
        if len(pairs)<30:
            yield prefix+' insufficient'
            continue
        if not all(b['display']==1 for a,b in pairs):
            raise ValueError('expected one direct write in each matched trial')
        gpu=[b['gpu']-a['gpu'] for a,b in pairs]
        yield (prefix+f' wins={sum(d<0 for d in gpu)} meanGPU={mean(gpu):+.3f} '+
               ' '.join(f'{k}={median(b[k]-a[k] for a,b in pairs):+.3f}' for k in
                        ('gpu','gpu1','gpu2','gpu3','cpu','interval','passes')))
        for direction in (-1,1):
            deltas=[b['gpu']-a['gpu'] for a,b in pairs if b['block']-a['block']==direction]
            if deltas:
                yield f'  trial block offset {direction:+d} n={len(deltas)} median GPU={median(deltas):+.3f}'


def report(folder,sensors,missing=None,screen=False):
    gaps=latency_rows((folder/'latency.txt').read_text())[0]
    frames=verified_frames((folder/'cost.log').read_text(),gaps[0][0],gaps[-1][1],missing)
    log=(sensors/'selection.log').read_text()
    if 'HarbourDirect: display=1' not in log:
        raise ValueError('no display pipeline')
    if screen and 'HarbourRgba: screen=1' not in log:
        raise ValueError('no display write pipeline')
    _,times,_=validate(log,True)
    if times[0]-gaps[0][0]<15e9 or times[-1]>gaps[-1][1]:
        raise ValueError('incomplete route')
    rows=list(records(frames,list(clock_samples(sensors)),screen))
    for label,a,b in [('dock',gaps[0][0],times[0]),('leg1',*times[:2]),('leg2',*times[2:])]:
        yield from window(label,[r for r in rows if a<=r['start'] and r['end']<=b])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('sensors',type=Path)
    parser.add_argument('--missing-serial',type=int)
    parser.add_argument('--screen',action='store_true',help='test I-068 writes with fixed display loads')
    args=parser.parse_args()
    for line in report(args.folder,args.sensors,args.missing_serial,args.screen):
        print(line)
