"""I-060. Compare fixed colour and depth paths and profile segment nine in motion."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re
from statistics import median, mean

from gpu_eight import decode, labels
from gpu_loads8 import CAUSES, decode as decode_loads
from gpu_matrix import verified_frames
from gpu_slices import KINDS, segments
from harbour_frames import latency_rows
from opening_retry import clock_samples
from route_memory import verify, phase, compare, match
from route_pair import validate
from route_trial import SECOND

MODES = {'base': (0,0), 'combo': (1,3), 'rgba': (1,0), 'depth': (0,3)}


def verify_paths(frames, mode):
    colour, depth = MODES[mode]
    verify(frames, 'base', rgba_override=colour)
    expected = dict(depth8Plan=depth,zPlan=depth,depth8On=int(bool(depth)),zOn=int(bool(depth)))
    for f in frames:
        for r in f:
            if any(r.get(k)!=v for k,v in expected.items()):
                raise ValueError('inconsistent depth schedule')
            for k in ('depth8Loads','zWrites'):
                if r.get(k,-1)<0 or (not depth and r[k]):
                    raise ValueError('unexpected depth activity')


def tags(log):
    data = {}
    chunks = defaultdict(list)
    for name,i,text in re.findall(r'\b(slices|nine|tail9|tex9)=(\d+) (.+)',log):
        serial=int(i)
        if name=='tex9':
            offset,*tokens=text.split()
            if int(offset)!=len(chunks[serial]) or not tokens:
                raise ValueError('incomplete texture journal')
            chunks[serial].extend(tokens)
        else:
            if (name,serial) in data:
                raise ValueError('duplicate GPU tag')
            data[name,serial]=text
    return data,chunks


def reloads(loads):
    previous = {}
    for x in loads:
        key = x.obj, x.level
        if key in previous:
            old = previous[key]
            if not x.generation or not old.generation:
                status = "untracked"
            elif x.generation == old.generation:
                status = "same generation"
            else:
                status = "changed generation"
            # Array slices can share a tag. There is no slice ID in tex9.
            scope = 'same gap' if x.ordinal == old.ordinal else 'later gap'
            yield CAUSES[x.cause], status, scope, f'{x.width}x{x.height} f{x.fmt}'
        previous[key] = x


def paired(data, chunks, row, phase_id, span, repeats=None):
    serial=row['serial']
    raw=data.get(('nine',serial),'')
    # A short segment may have no pass on this offset, yet still
    # contribute its final gap. Never discard an expected measurement.
    decoded = list(decode(raw,phase_id,span)) if raw or phase_id < span[2] else []
    loads=decode_loads(chunks.get(serial,[]),span,tail=True)
    if repeats is not None:
        repeats.update(reloads(loads))
    by_pass=defaultdict(list)
    seen = set()
    repeated_gaps = set()
    for x in loads:
        identity = (x.ordinal, x.obj, x.level, x.generation)
        if x.generation and identity in seen:
            repeated_gaps.add(x.ordinal-1)
        seen.add(identity)
        by_pass[x.ordinal-1].append(f'{x.width}x{x.height} f{x.fmt} '+('direct' if x.direct else 'buffer'))
    tail=data.get(('tail9',serial))
    if (tail is not None)!=(span[2]%4==phase_id):
        raise ValueError('wrong final gap rotation')
    entries=[tuple(map(int,t.split(','))) for t in raw.split()]
    if tail:
        mask,n,c,ns=map(int,tail.split(','))
        if min(mask,n,c,ns)<0 or mask>>len(KINDS) or mask.bit_count()>n or bool(n)!=bool(mask):
            raise ValueError('bad tail counters')
        if (n+sum(t[1] for t in entries)>span[4] or c+sum(t[2] for t in entries)>span[5]
                or ns+sum(t[-1] for t in decoded)>span[0]):
            raise ValueError('tail exceeds slice')
        entries.append((mask,n,c,0,0,ns,0))
        decoded.append(('tail',labels(mask,KINDS) or 'no dispatch',ns))
    for j,(mask,n,c,_,_,ns,_) in enumerate(entries):
        items=by_pass[phase_id+4*j]
        if bool(mask&16)!=bool(items) or len(items)>n or (mask==16 and n!=len(items)):
            raise ValueError('texture dispatch mismatch')
        if phase_id+4*j in repeated_gaps:
            decoded.append(('repeat-gap',f'{len(items)} texture dispatches',ns))
        if items:
            key=items[0] if mask==16 and len(set(items))==1 else 'mixed'
            decoded.append(('texture',key,ns))
            if key == 'mixed':
                signature = ', '.join(f'{count}x {item}' for item,count in sorted(Counter(items).items()))
                other = labels(mask & ~16, KINDS)
                if c:
                    other = (other + ' + ' if other else '') + 'buffer copy'
                decoded.append(('mixed',signature + (' with ' + other if other else ''),ns))
    return decoded


def profile(frames, metadata):
    data,chunks=metadata
    rotations=Counter()
    repeats=Counter()
    times=Counter()
    repeat_samples = 0
    spans=[]
    empty=[]
    for f in frames:
        if len(f)!=3 or f[2]['draws']<2000 or f[2]['frame']%5:
            continue
        r=f[2]
        s=segments(data['slices',r['serial']],r['ns'])
        if s[8][2]==0:
            empty.append(s[8][0])
            continue
        spans.append(s)
        p=r['frame']//5%4
        rotations[p]+=1
        for kind,name,ns in paired(data,chunks,r,p,s[8],repeats):
            times[kind,name,p]+=ns
            repeat_samples += kind == 'repeat-gap'
    if len(rotations)!=4:
        raise ValueError(f'insufficient rotations {rotations}')
    if empty:
        yield f'No ninth render pass, excluded {len(empty)} samples, mean {mean(empty)/1e6:.3f} ms'
    share=median(sum(x[0] for x in s[6:])/sum(x[0] for x in s) for s in spans)
    yield (f'samples={len(spans)} phases={dict(rotations)} late={share:.2%} '
           + 'mean 7/8/9 ms '+' '.join(f'{mean(s[i][0] for s in spans)/1e6:.3f}' for i in (6,7,8)))
    yield f'Repeat object and level {sum(repeats.values())} of {sum(s[8][14] for s in spans)} loads'
    for (cause,status,scope,layout),count in repeats.most_common():
        yield f'  {count} {cause}, {status}, {scope}, {layout}'
    yield f'Timed same-generation repeat gaps {repeat_samples}'
    if all(len(s[8]) == 6 + 2*len(KINDS) for s in spans):
        for j, label in enumerate(KINDS):
            calls = [s[8][6+2*j] for s in spans]
            groups = [s[8][7+2*j] for s in spans]
            if any(calls):
                yield f'  {label} mean calls={mean(calls):.2f} groups={mean(groups):.0f}'
    for kind in ('pass','gap','tail','texture','mixed','repeat-gap'):
        estimates={name:sum(times[k,name,p]/rotations[p] for p in rotations)/1e6
                   for k,name,_ in list(times) if k==kind}
        yield f'{kind} {sum(estimates.values()):.3f} ms'
        for name,value in sorted(estimates.items(),key=lambda x:-x[1])[:8]:
            yield f'  {value:.3f} {name}'


def clock_filter(control, trial, moving):
    # Require equal bracketing samples in both launches. Clocks can still
    # change between samples, so keep the unrestricted estimate alongside it.
    pairs=[(left,right) for left,right in match(control,trial,moving)
           if left['mhz'] and left['mhz']==right['mhz']]
    if len(pairs)<30:
        return f'equal sampled clocks, insufficient matches ({len(pairs)})'
    changes=[(b['gpu']-a['gpu'])/1e6 for a,b in pairs]
    return (f'equal sampled clocks n={len(changes)} '
            f'GPU wins={sum(v<0 for v in changes)} median={median(changes):+.3f} ms')


def run(folder, sensors, mode, missing=None):
    from gpu_depth8 import steady_clock
    log=(folder/'cost.log').read_text()
    markers=(sensors/'selection.log').read_text()
    for flag in ('HarbourRgba: ready=1','HarbourDirect: depth8=1','HarbourDirect: zwrite=1'):
        if flag not in markers:
            raise ValueError(f'no pipeline marker for {flag}')
    _,times,_=validate(markers,True)
    gaps=latency_rows((folder/'latency.txt').read_text())[0]
    start,end=gaps[0][0],gaps[-1][1]
    if times[0]-3*SECOND<start or times[3]>end:
        raise ValueError('incomplete route')
    frames=verified_frames(log,start,end,missing)
    verify_paths(frames,mode)
    clock=list(clock_samples(sensors))
    result={}
    moving=[]
    metadata=tags(log)
    for label,a,b in [('dock',times[0]-3*SECOND,times[0]),('leg1',*times[:2]),('leg2',*times[2:])]:
        summary,rows=phase(frames,gaps,'base',a,b)
        for row in rows:
            t=a+row['offset']
            row['mhz']=steady_clock(clock,t-row['interval'],t)
        rates=[v for t,v in clock if a<=t<=b]
        if len(rates)<6:
            raise ValueError('short GPU clock record')
        window=[f for f in frames if a<=f[0]['issue'] and f[-1]['issue']<=b]
        activity=[mean(sum(r[k] for r in f) for f in window) for k in ('rgba','depth8Loads','zWrites')]
        if [bool(x) for x in activity]!=[bool(MODES[mode][i]) for i in (0,1,1)]:
            raise ValueError('selected path inactive')
        print(mode,label,summary,f'MHz={mean(rates):.1f} colour/load/write={activity[0]:.1f}/{activity[1]:.1f}/{activity[2]:.1f}')
        steady = [r['gpu']/1e6 for r in rows if r['mhz']==1050]
        if steady:
            print('  steady 1050 MHz',len(steady),f'median GPU ms {median(steady):.3f}')
        if label!='dock':
            moving.extend(window)
        result[label]=rows
    for name,window in [('movement',moving),('whole',frames)]:
        print(mode,name)
        print(*profile(window,metadata),sep='\n')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for mode in MODES:
        parser.add_argument('--'+mode,nargs=2,type=Path,metavar=('CAPTURE','SENSORS'))
        parser.add_argument('--'+mode+'-missing',type=int)
    args=parser.parse_args()
    runs={k:run(*getattr(args,k),k,getattr(args,k+'_missing')) for k in MODES if getattr(args,k)}
    if not runs:
        parser.error('specify at least one route')
    for a,b in [('base','combo'),('base','rgba'),('rgba','combo'),('base','depth'),('depth','combo')]:
        if a in runs and b in runs:
            for label in runs[a]:
                for summarize in (compare,clock_filter):
                    print(label,b,'minus',a,summarize(runs[a][label],runs[b][label],label!='dock'))
