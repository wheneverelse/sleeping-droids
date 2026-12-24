"""I-063. Attribute Vulkan pass transitions across large submissions."""
from collections import Counter, defaultdict
from statistics import mean, median
from pathlib import Path
import argparse
import re

from gpu_matrix import verified_frames
from gpu_slices import KINDS
from harbour_frames import latency_rows

STRIDE = 16


def tags(log):
    spans = {}
    edges = defaultdict(list)
    for kind, key, data in re.findall(r'\b(slices|edges)=(\d+) (.+)', log):
        serial = int(key)
        if kind == 'slices':
            if serial in spans:
                raise ValueError('duplicate slices')
            spans[serial] = [tuple(map(int,t.split(','))) for t in data.split()]
        else:
            offset, *tokens = data.split()
            if int(offset) != len(edges[serial]) or not 1 <= len(tokens) <= 32:
                raise ValueError('incomplete edge journal')
            edges[serial].extend(tokens)
    return spans, edges


def decode(row, phase, spans, tokens):
    prev = (0,)*20
    labels = []
    for segment, s in enumerate(spans, 1):
        if len(s)!=20 or any(a<b for a,b in zip(s,prev)) or sum(s[6::2])!=s[4]:
            raise ValueError('invalid slice counters')
        labels.extend([segment]*(s[2]-prev[2]))
        prev=s
    if not 2<=len(spans)<=9 or prev[0]!=row['ns']:
        raise ValueError('incomplete slices')
    indices = range(1+phase,len(labels),STRIDE)
    if len(indices)!=len(tokens):
        raise ValueError('incomplete rotation')
    elapsed=draws=0
    for i,token in zip(indices,tokens):
        seg,flags,kinds,n,shader,mixed,gap,render = (
            int(v,16 if j==4 else 10) for j,v in enumerate(token.split(',')))
        if (seg!=labels[i] or min(flags,kinds,n,shader,gap,render)<0 or flags>=64
                or kinds>>len(KINDS) or bool(kinds)!=bool(flags&4)
                or mixed not in (0,1) or mixed and n<2 or not n and shader):
            raise ValueError('invalid transition')
        draws+=n
        elapsed+=gap+render
        if draws>prev[1] or elapsed>prev[0]:
            raise ValueError('transition exceeds submission')
        reason='+'.join([name for j,name in enumerate(KINDS) if kinds&(1<<j)] +
                        [name for bit,name in ((1,'upload'),(2,'copy'),(8,'image')) if flags&bit])
        if not reason:
            reason='barrier only' if flags&16 else 'no tracked work'
        target='same' if flags&32 else 'changed'
        group=('empty' if not n else 'mixed' if mixed else 'unidentified' if not shader
               else 'no pixel shader' if shader==2**64-1 else f'{shader:016x}')
        yield seg,target,reason,group,gap,render


def analyze(frames, log):
    spans, edges = tags(log)
    rotations=Counter()
    buckets=defaultdict(Counter)
    sizes=Counter()
    exact=Counter()
    sampled=[]
    ordinary=[]
    slots=defaultdict(list)
    for f in frames:
        if len(f)!=3 or f[1]['draws']<256 or f[2]['draws']<2000:
            continue
        total=sum(r['ns'] for r in f)
        if f[2]['frame']%5:
            ordinary.append(total)
            continue
        sampled.append(total)
        phase=f[2]['frame']//5%STRIDE
        rotations[phase]+=1
        sizes[phase]+=total
        for index,r in enumerate(f,1):
            slots[index].append(r['ns'])
            if index==1:
                continue
            serial=r['serial']
            before=0
            for seg,s in enumerate(spans.get(serial,[]),1):
                exact[index,seg,phase]+=s[0]-before
                before=s[0]
            for seg,target,reason,group,gap,render in decode(
                    r,phase,spans.get(serial,[]),edges.get(serial,[])):
                focus = []
                if target=='same' and reason=='upload':
                    focus.append(f'upload slot {index} segment {seg}')
                for category in (*focus,'all',f'slot {index}',f'slot {index} segment {seg}',
                                 f'{target} {reason}', f'shader {group}',
                                 f'{target} {reason} / {group}'):
                    c=buckets[category]
                    c[phase,'count']+=1
                    c[phase,'gap']+=gap
                    c[phase,'pass']+=render
    if len(rotations)!=STRIDE or not ordinary:
        raise ValueError(f'incomplete phase coverage {rotations}')
    yield (f'Sampled {len(sampled)} median {median(sampled)/1e6:.3f} ms, ordinary '
           f'{len(ordinary)} median {median(ordinary)/1e6:.3f} ms, phases {dict(rotations)}')
    total=mean(sizes[p]/rotations[p] for p in rotations)/1e6
    yield f'Phase-balanced summed GPU {total:.3f} ms, unweighted slot means '+ ' '.join(
        f'{mean(slots[i])/1e6:.3f}' for i in (1,2,3))
    measured={}
    for index,seg,_ in exact:
        measured[index,seg]=mean(exact[index,seg,p]/rotations[p] for p in rotations)/1e6
    for (index,seg),ms in sorted(measured.items(), key=lambda item:-item[1]):
        yield f'Direct {index}.{seg} {ms:.3f} ms {ms/total:.2%}'
    summary={}
    for name,c in buckets.items():
        count,gap,render=(sum(c[p,k]/rotations[p] for p in rotations)
                          for k in ('count','gap','pass'))
        summary[name]=(count,gap/1e6,render/1e6)
    yield 'Passes per frame | gap ms | pass ms | combined share of summed GPU | group'
    for subset in (['all','slot 2','slot 3'],
                   [k for k in summary if k.startswith('slot') and 'segment' in k],
                   [k for k in summary if k.startswith('upload slot')],
                   [k for k in summary if k.startswith(('same','changed')) and '/' not in k],
                   [k for k in summary if k.startswith('shader')],
                   [k for k in summary if '/' in k]):
        for name in sorted(subset,key=lambda k:-sum(summary[k][1:]))[:16]:
            count,gap,render=summary[name]
            yield f'{count:7.2f} {gap:7.3f} {render:7.3f} {(gap+render)/total:6.2%} {name}'


LATE_SHADERS = ('b2d46241bf5bf01a', 'd4e639c5162d3ffd', 'bd214e934bf27a4c')


def late_uploads(frames, log):
    """Raw transition counts, never extrapolated to a whole frame."""
    spans, edges = tags(log)
    counts = defaultdict(Counter)
    phases = Counter()
    for f in frames:
        if (len(f) != 3 or f[1]['draws'] < 256 or f[2]['draws'] < 2000 or
                f[2]['frame'] % 5 or any(r['indexMode'] for r in f)):
            continue
        r = f[2]
        phase = r['frame'] // 5 % STRIDE
        phases[phase] += 1
        serial = r['serial']
        for seg, target, reason, group, _, _ in decode(
                r, phase, spans.get(serial, []), edges.get(serial, [])):
            if seg == 9 and group in LATE_SHADERS:
                counts[group][target, reason] += 1
    if not phases:
        raise ValueError('no sampled index-off frames')
    yield f'frames={sum(phases.values())} offsets={len(phases)}/{STRIDE}'
    for group in LATE_SHADERS:
        hits = counts[group]
        yield (f'{group} observations={sum(hits.values())} '
               f'same target upload only={hits["same", "upload"]} '
               f'other={[(key, n) for key, n in hits.items() if key != ("same", "upload")]}')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--missing-serial',type=int)
    parser.add_argument('--stream',action='store_true',help='read a PID-scoped log without presentation data')
    parser.add_argument('--late-uploads',action='store_true',help='inspect three late groups with private indices off')
    parser.add_argument('--quick',action='store_true',help='first 30 seconds of a menu-confirmed stream')
    args=parser.parse_args()
    if args.quick and not args.stream:
        parser.error('--quick requires --stream')
    if args.stream:
        log=args.folder.read_text()
        if args.quick:
            from gpu_rank9 import opening_prefix
            log = opening_prefix(log)
        start,end=0,2**63-1
    else:
        log=(args.folder/'cost.log').read_text()
        gaps=latency_rows((args.folder/'latency.txt').read_text())[0]
        start,end=gaps[0][0],gaps[-1][1]
    frames=verified_frames(log,start,end,args.missing_serial)
    run = late_uploads if args.late_uploads else analyze
    print(*run(frames,log),sep='\n')
