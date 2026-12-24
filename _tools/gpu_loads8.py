"""I-054. Join segment 8 texture activity to sampled gaps without exposing addresses."""
import argparse
from collections import Counter, defaultdict, namedtuple
from pathlib import Path
import re

from gpu_eight import analyze
from gpu_slices import segments
from opening_focus import read_capture

Load = namedtuple('Load', 'ordinal obj source width height fmt shader tiled endian level convert groups cause generation age direct')
CAUSES = ('unclassified','CPU','other GPU','covering resolve','partial resolve','page only')


def decode(tokens, span, *, tail=False):
    if len(span)<16:
        raise ValueError('texture dispatch counters required')
    rows = []
    for token in tokens:
        values = tuple(map(int, token.split(',')))
        if len(values) != len(Load._fields) or min(values) < 0:
            raise ValueError('invalid texture record')
        r = Load(*values)
        if (not min(r.obj,r.source,r.width,r.height,r.groups) or not 1 <= r.ordinal <= span[2]+int(tail)
                or r.cause >= len(CAUSES) or bool(r.generation) != (r.cause >= 3)
                or (r.age and not r.generation) or max(r.tiled,r.direct,r.convert)>1
                or (rows and r.ordinal < rows[-1].ordinal)):
            raise ValueError('invalid texture metadata')
        rows.append(r)
    if len(rows) != span[14] or sum(r.groups for r in rows) != span[15]:
        raise ValueError('missing loads or dispatch group mismatch')
    return rows


def report(frames, log):
    analyze(frames,log)
    tagged = {(k,int(i)):s for k,i,s in re.findall(r'\b(eight|slices)=(\d+) (.+)',log)}
    chunks = defaultdict(list)
    for i,offset,data in re.findall(r'\btex8=(\d+) (\d+) (.+)',log):
        batch = chunks[int(i)]
        if len(batch) != int(offset):
            raise ValueError('missing or duplicate texture chunk')
        batch.extend(data.split())
    loads, causes, groups, phases, costs = (Counter() for _ in range(5))
    ids, sources, repeats, ages = defaultdict(set), defaultdict(set), Counter(), Counter()
    for f in frames:
        if len(f)!=3 or f[2]['draws']<2000 or f[2]['frame']%5:
            continue
        r = f[2]
        serial = r['serial']
        span = segments(tagged['slices',serial],r['ns'])[7]
        phase = r['frame']//5%4
        phases[phase] += 1
        by_pass = defaultdict(list)
        previous = {}
        for x in decode(chunks[serial],span):
            key = f'{x.width}x{x.height} f{x.fmt} shader{x.shader} ' + ('direct' if x.direct else 'buffer')
            by_pass[x.ordinal-1].append(key)
            loads[key] += 1
            groups[key] += x.groups
            causes[key,x.cause] += 1
            ids[key].add(x.obj)
            sources[key].add(x.source)
            if x.generation:
                ages[x.age] += 1
            k = x.obj,x.level
            if k in previous:
                repeats[x.cause] += 1
            previous[k] = x.generation
        for j,token in enumerate(tagged['eight',serial].split()):
            mask,n,c,d,families,gap,render = map(int,token.split(','))
            batch = by_pass[phase+4*j]
            if bool(mask&16) != bool(batch) or len(batch)>n or (mask==16 and n!=len(batch)):
                raise ValueError('inconsistent sampled dispatches')
            if batch:
                key = batch[0] if mask==16 and len(set(batch))==1 else 'mixed'
                costs[phase,key] += gap
    count = sum(phases.values())
    yield f'{count} samples, {sum(loads.values())} loads, phases {dict(phases)}'
    yield 'Repeat object and level within segment by cause ' + str(dict(repeats))
    yield 'Subsequent resolve counts ' + str(ages.most_common(10))
    for key in list(loads) + ['mixed']:
        ms = sum(costs[p,key]/phases[p] for p in phases)/1e6
        reasons = {CAUSES[i]:causes[key,i] for i in range(len(CAUSES)) if causes[key,i]}
        yield (f'{key} gap estimate {ms:.3f} ms, loads={loads[key]} groups={groups[key]} '
               f'objects={len(ids[key])} sources={len(sources[key])} {reasons}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--missing-serial',type=int)
    args = parser.parse_args()
    frames,_,log = read_capture(args.folder,args.missing_serial)
    print(*report(frames,log),sep='\n')
