"""I-059. Compare early write notifications in alternating complete 20-frame blocks."""
from collections import defaultdict
from pathlib import Path
from statistics import median, mean
import argparse

from opening_focus import read_capture, adjacent, phases, neighbours
from opening_retry import clock_samples


def enabled(block,plan,span):
    if span not in (20,31) or plan not in (1,2,3,4):
        raise ValueError('unknown schedule')
    odd = block%4 in (1,2) if span==31 else bool(block%2)
    return odd==bool(plan%2)


def verify_row(r,plan):
    span = r.get('guardSpan',20)
    on = enabled(r['frame']//span,plan,span)
    width = (4 if plan<=2 else 2) if on else 0
    if (r.get('guardPlan')!=plan or r.get('guardWidth')!=width or
            min(r.get('guardEvents',-1),r.get('guardExtra',-1))<0 or
            r['guardExtra']>r['aPages'] or (not on and r['guardExtra'])):
        raise ValueError('inconsistent guard activity')


def candidates(frames,start,end,clocks=None):
    from opening_focus import ordinary_pairs
    arms = ([],[])
    for prev,f in ordinary_pairs(frames,start,end):
        a,b = prev[-1],f[-1]
        # Skip the first quarter of each block to reduce transition effects.
        if b['frame']%b.get('guardSpan',20) < 5:
            continue
        def total(key):
            return sum(r[key] for r in f)
        from gpu_depth8 import steady_clock
        rate = steady_clock(clocks,a['issue'],b['issue']) if clocks else None
        arms[bool(b['guardWidth'])].append(dict(
            rate=rate,draws=[r['draws'] for r in f],offset=b['issue']-start,
            calls=total('aCalls'), callbacks=total('guardEvents'),
            uploadKiB=total('bytes')/1024, protect=total('aProtect')/1e6,
            request=total('rangeWall')/1e6, second=(f[1]['issue']-f[0]['issue'])/1e6,
            cpu=(b['issueCpu']-a['issueCpu'])/1e6, gpu=total('ns')/1e6,
            interval=(b['issue']-a['issue'])/1e6))
    return arms


def summarize_matches(pairs,lite=False):
    if not pairs:
        return 'no matches'
    keys=('calls','callbacks','uploadKiB','protect','request','second','cpu','gpu','interval')
    if lite:
        keys=tuple(k for k in keys if k!='protect')
    return (f'{len(pairs)} matched pairs, trial minus control median '
            + ' '.join(f'{k}={median(b[k]-a[k] for a,b in pairs):+.3f}' for k in keys))


def matched(frames,start,end):
    from route_memory import match
    return summarize_matches(list(match(*candidates(frames,start,end),False)), 'guardSpan' in frames[0][0])


def crossover(first, second, plan, sensors=None):
    from route_memory import match
    if first[0][0][0].get('guardSpan',20)!=second[0][0][0].get('guardSpan',20):
        raise ValueError('different schedules')
    runs = []
    for (frames,gaps,_),p in [(first,plan),(second,plan+1)]:
        for f in frames:
            for r in f:
                verify_row(r,p)
        clocks=list(clock_samples(sensors[len(runs)])) if sensors else None
        runs.append({label:candidates(frames,start,end,clocks)
                     for label,start,end in phases(gaps)[1]})
    for label,arms in runs[0].items():
        other=runs[1][label]
        pairs=list(match(arms[0],other[1],True))+list(match(other[0],arms[1],True))
        if pairs:
            yield label+' faster pairs '+ ' '.join(
                f'{k}={sum(b[k]<a[k] for a,b in pairs)}/{len(pairs)}'
                for k in ('cpu','interval','gpu','second','request'))
            if sensors:
                stable=[(a,b) for a,b in pairs if a['rate'] and b['rate']]
                same=sum(a['rate']==b['rate'] for a,b in stable)
                yield f'{label} stable clock pairs={len(stable)} equal MHz={same}'
        yield label+' across runs '+summarize_matches(pairs,'guardSpan' in first[0][0][0])


def report(frames,gaps,clocks,plan):
    flat = [r for f in frames for r in f]
    for r in flat:
        verify_row(r,plan)
    spans = {r.get('guardSpan',20) for r in flat}
    if len(spans)!=1:
        raise ValueError('mixed block sizes')
    span = spans.pop()
    if span==20:
        list(neighbours(flat))
    else:
        if any(r['aProtect'] or r['aLock'] for r in flat):
            raise ValueError('unexpected per-call timers')
        yield '31-frame ABBA. Per-call protection and alias lock timers disabled.'
    if not sum(r['guardExtra'] for r in flat):
        raise ValueError('no additional protections')
    for label,start,end in phases(gaps)[1]:
        yield label+' '+matched(frames,start,end)
        groups=defaultdict(list)
        for previous,f in adjacent(frames):
            a,b=previous[-1],f[-1]
            if a['issue']<start or b['issue']>end:
                continue
            def total(key):
                return sum(r[key] for r in f)
            groups[b['frame']//span].append(dict(
                offset=b['frame']%span, start=a['issue'], end=b['issue'],
                calls=total('aCalls'), events=total('guardEvents'), extra=total('guardExtra'),
                uploads=total('uploads'), draws=total('draws'), protect=total('aProtect')/1e6,
                lock=total('lockWall')/1e6, request=total('rangeWall')/1e6,
                cpu=(b['issueCpu']-a['issueCpu'])/1e6, gpu=total('ns')/1e6,
                interval=(b['issue']-a['issue'])/1e6))
        kept={i:g for i,g in groups.items() if [r['offset'] for r in g]==list(range(span))}
        for on in (False,True):
            blocks=[g for i,g in kept.items() if enabled(i,plan,span)==on]
            samples=[c for g in blocks for t,c in clocks if g[0]['start']<=t<g[-1]['end']]
            if len(blocks)<2 or not samples:
                raise ValueError('insufficient complete blocks')
            rows=[r for g in blocks for r in g]
            yield (f'{label} on={int(on)} n={len(rows)} MHz={mean(samples):.1f} '
                   + ' '.join(f'{k}={mean(r[k] for r in rows):.3f}' for k in rows[0]
                              if k not in ('offset','start','end') and (span==20 or k!='protect')))
        for k in ('cpu','interval'):
            diff=[(-1 if enabled(i,plan,span) else 1)*(mean(r[k] for r in kept[i+1])-mean(r[k] for r in g))
                  for i,g in kept.items() if i%2==0 and i+1 in kept]
            if diff:
                yield f'{label} {k} median={median(diff):+.3f} blocks ' + ' '.join(f'{x:+.3f}' for x in diff)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('sensors',type=Path)
    parser.add_argument('--plan',type=int,required=True,choices=(1,2,3,4))
    parser.add_argument('--missing-serial',type=int)
    parser.add_argument('--reverse',type=Path,help='complete capture using the following even plan')
    parser.add_argument('--reverse-sensors',type=Path)
    args=parser.parse_args()
    if args.reverse_sensors and not args.reverse:
        parser.error('--reverse-sensors requires --reverse')
    first=read_capture(args.folder,args.missing_serial)
    frames,gaps,_=first
    print(*report(frames,gaps,list(clock_samples(args.sensors)),args.plan),sep='\n')

    if args.reverse:
        if not args.plan%2:
            parser.error('--reverse requires an odd initial plan')
        sensors=(args.sensors,args.reverse_sensors) if args.reverse_sensors else None
        print(*crossover(first,read_capture(args.reverse),args.plan,sensors),sep='\n')
