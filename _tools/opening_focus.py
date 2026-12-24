"""I-047. Split inclusive range timings into non-overlapping wall spans."""
import argparse
import re
from pathlib import Path
from statistics import median

from gpu_matrix import verified_frames
import gpu_eight
import gpu_passmap
import gpu_slices
from harbour_frames import latency_rows
from issue_timing import slot, validate
from opening_cost import phases
from route_memory import match, verify


def split(row):
    request, lock, upload, valid, watch = (row[k] for k in (
        'rangeWall','lockWall','uploadWall','validWall','watchWall'))
    # MakeRangeValid can run on a GPU write with no CPU upload. Watch time
    # covers both contexts; never subtract it from the upload-only valid time.
    if min(request, lock, upload, valid, watch) < 0 or lock + upload > request or valid > upload:
        raise ValueError('inconsistent inclusive memory spans')
    return dict(rangeOther=request-lock-upload, lock=lock, validatePages=valid,
                uploadOther=upload-valid, request=request, watchAll=watch)


def adjacent(frames):
    for prev, current in zip(frames, frames[1:]):
        if (prev[-1]['serial'] + 1 == current[0]['serial']
                and prev[-1]['frame'] + 1 == current[0]['frame']):
            yield prev, current


def neighbours(rows):
    fields = ('aPages','aSingles','aSame','aForward','aBackward','aNear',
              'aOverlap','aRecent','aTouchNs')
    if not any(k in r for r in rows for k in fields):
        return
    for r in rows:
        if any(r.get(k,-1)<0 for k in fields):
            raise ValueError('incomplete page neighbourhood')
        n = r['aCalls']
        pairs = max(n-1,0)
        touching = r['aForward']+r['aBackward']
        if (not touching <= r['aRecent'] <= pairs or r['aSame']>pairs
                or touching+r['aNear']+r['aOverlap']>pairs
                or r['aSingles']>n or r['aPages']<2*n-r['aSingles']
                or r['aTouchNs']>r['aProtect'] or (not touching and r['aTouchNs'])):
            raise ValueError('invalid page neighbourhood')
    totals = {k:sum(r[k] for r in rows) for k in (*fields,'aCalls')}
    yield 'slot 2 protection totals ' + ' '.join(f'{k}={v}' for k,v in totals.items())
    yield (f"slot 2 mean time in calls touching previous range "
           f"{totals['aTouchNs']/len(rows)/1e6:.4f} ms")


def aliases(rows):
    fields = [h + k for h in 'ace' for k in ('Visits', 'Calls', 'Lock', 'Protect')]
    if not any(k in r for r in rows for k in fields):
        return
    for r in rows:
        if any(r.get(k, -1) < 0 for k in fields):
            raise ValueError('incomplete alias counters')
        if sum(r[h+'Lock'] + r[h+'Protect'] for h in 'ace') > r['watchWall']:
            raise ValueError('alias times exceed watch scope')
    if not any(r[h+'Visits'] for r in rows for h in 'ace'):
        raise ValueError('empty alias probe')
    for h in 'ace':
        visits, calls, lock, protect = (
            median(r[h+k] for r in rows) for k in ('Visits', 'Calls', 'Lock', 'Protect'))
        yield (f'slot 2 {h.upper()} visits={visits:g} calls={calls:g} '
               f'lock={lock/1e6:.3f} protect={protect/1e6:.3f} ms')
    combined = median(r['lockWall'] + sum(r[h+'Lock'] for h in 'ace') for r in rows)
    yield f'slot 2 first range and alias locks median={combined/1e6:.3f} ms'
    yield 'slot 2 protection totals ' + ' '.join(
        f"{h.upper()}={sum(r[h+'Calls'] for r in rows)}" for h in 'ace')
    lock = sum(r[h+'Lock'] for r in rows for h in 'ace')
    protect = sum(r[h+'Protect'] for r in rows for h in 'ace')
    wall = sum(r['watchWall'] for r in rows)
    if not wall:
        raise ValueError('missing watch time')
    yield f'slot 2 aggregate watch share lock={lock/wall:.2%} protect={protect/wall:.2%}'


def ordinary_pairs(frames, start, end):
    for prev, f in adjacent(frames):
        if (len(f) == 3 and f[-1]['frame'] % 5 and prev[-1]['issue'] >= start
                and f[-1]['issue'] <= end):
            yield prev, f


def compare(control, trial):
    def rows(data):
        frames, gaps, _ = data
        for label, start, end in phases(gaps)[1]:
            window = []
            for prev, f in ordinary_pairs(frames, start, end):
                a, b = prev[-1], f[-1]
                window.append(dict(
                    draws=[r['draws'] for r in f], offset=b['issue']-start,
                    **{k:sum(r[k] for r in f) for k in ('uploads','breaks','passes','direct','privateBytes','bytes')},
                    expanded=sum(r.get('expanded',0) for r in f),
                    extra=sum(r.get('extra',0) for r in f), third=f[2]['ns'],
                    cpu=b['issueCpu']-a['issueCpu'], interval=b['issue']-a['issue'],
                    gpu=sum(r['ns'] for r in f), second=f[1]['issue']-f[0]['issue'],
                    request=f[1]['rangeWall'], watch=f[1]['watchWall'], lock=f[1]['lockWall']))
            yield label, window

    for (label, left), (_, right) in zip(rows(control), rows(trial), strict=True):
        pairs = list(match(left, right, moving=True))
        if len(pairs) < 30:
            raise ValueError('insufficient matched frames')
        yield f'{label} {len(pairs)} pairs, median change ms ' + ' '.join(
            f'{k}={median(b[k]-a[k] for a,b in pairs)/1e6:+.3f}'
            for k in ('cpu','interval','gpu','second','third','request','watch','lock'))
        yield f'{label} median count changes ' + ' '.join(
            f'{k}={median(b[k]-a[k] for a,b in pairs):+g}'
            for k in ('uploads','breaks','passes','direct','privateBytes','bytes','expanded','extra'))


def summarize(frames, gaps):
    _, periods = phases(gaps)
    for label, start, end in periods:
        second = []
        groups = [[], [], []]
        for prev, f in ordinary_pairs(frames, start, end):
            second.append(f[1])
            for group, a, b in zip(groups, [prev[-1],*f[:-1]], f):
                group.append(dict(**slot(a,b), **split(b)))
        if len(groups[0]) < 30:
            raise ValueError('insufficient three-submission frames')
        times = [y-x for x,y,_ in gaps if start <= x and y <= end]
        if not times:
            raise ValueError('missing display intervals')
        yield (f'{label} {len(times)*1e9/sum(times):.2f} FPS ({len(times)} intervals), '
               f'{len(groups[0])} ordinary frames, median ms')
        calls = sum(r['singleCalls'] for r in second)
        uploads = sum(r['uploads'] for r in second)
        yield 'slot 2 medians ' + ' '.join(
            f'{key}={median(r[key] for r in second):g}'
            for key in ('draws','singleCalls','uploads','bytes'))
        if calls and 'hits' in second[0]:
            hits = sum(r['hits'] for r in second)
            yield f'slot 2 resident hits {hits}/{calls} ({hits/calls:.2%})'
        if calls and uploads:
            yield (f"slot 2 aggregate request us per single call "
                   f"{sum(r['rangeWall'] for r in second)/calls/1000:.3f}, "
                   f"validation us per upload batch "
                   f"{sum(r['validWall'] for r in second)/uploads/1000:.3f}")
        if any('guardSpan' in r for r in second):
            if any(r.get('guardSpan') != 31 for r in second):
                raise ValueError('mixed guard modes')
            yield 'slot 2 alias timers and neighbour history disabled'
        else:
            yield from aliases(second)
            yield from neighbours(second)
        for i, rows in enumerate(groups,1):
            keys = ('interval','threadCpu','wallResidual','replay','priorSubmit','request',
                    'lock','rangeOther','validatePages','uploadOther','watchAll','gpu')
            yield f'slot {i} ' + ' '.join(
                f'{k}={median(r[k] for r in rows)/1e6:.3f}' for k in keys)


def check_ahead(frames, mode):
    total = 0
    for frame in frames:
        for r in frame:
            if r.get('aheadMode', 0) != mode:
                raise ValueError('unexpected read-ahead mode')
            n, size = r.get('expanded', 0), r.get('extra', 0)
            if (not 0 <= n*4096 <= size <= n*36863
                    or (mode not in (1, 2) and n)):
                raise ValueError('invalid read-ahead size')
            total += n
    if mode in (1, 2) and not total:
        raise ValueError('read-ahead never ran')


def check_resident(frames, mode):
    hits = changed = 0
    for frame in frames:
        for r in frame:
            if r.get('residentMode', 0) != mode:
                raise ValueError('unexpected resident mode')
            if 'residentMode' not in r:
                continue
            n, c, errors = (r.get(k, -1) for k in ('hits','changed','mismatch'))
            if (not 0 <= c <= n <= r['singleCalls'] or errors != 0
                    or (mode != 1 and c) or (not mode and n)):
                raise ValueError('inconsistent resident results')
            hits += n
            changed += c
    if mode and not hits:
        raise ValueError('no resident hits')
    return hits, changed


def read_capture(folder, missing=None, private_index=False, ahead=0, resident=0):
    gaps = latency_rows((folder/'latency.txt').read_text())[0]
    log = (folder/'cost.log').read_text()
    frames = verified_frames(log, gaps[0][0], gaps[-1][1], missing)
    validate(frames)
    verify(frames, 'base', private_index=private_index or bool(ahead))
    check_ahead(frames, ahead)
    check_resident(frames, resident)
    return frames, gaps, log


def report(folder, missing=None, passes=False, control=None, private_index=False, ahead=0, control_index=False, control_ahead=0,
           resident=0, control_resident=0):
    trial = read_capture(folder, missing, private_index, ahead, resident)
    frames, gaps, log = trial
    lines = list(summarize(frames, gaps))
    if resident:
        hits, changed = check_resident(frames, resident)
        lines.append(f'Whole window resident hits={hits} changed={changed} mismatches=0')
    if control:
        base = read_capture(control, private_index=control_index, ahead=control_ahead,
                            resident=control_resident)
        lines.extend(compare(base, trial))
    if passes:
        reader = gpu_eight if re.search(r'\beight=\d+ ', log) else gpu_passmap
        lines.extend([gpu_slices.summarize(frames, log), reader.analyze(frames, log)])
    return '\n'.join(lines)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--missing-serial', type=int)
    parser.add_argument('--passes', action='store_true')
    parser.add_argument('--control', type=Path, help='complete baseline capture for matched changes')
    parser.add_argument('--private-index', action='store_true')
    parser.add_argument('--ahead', type=int, choices=range(4), default=0)
    parser.add_argument('--control-index', action='store_true')
    parser.add_argument('--control-ahead', type=int, choices=range(4), default=0)
    parser.add_argument('--resident', type=int, choices=range(3), default=0)
    parser.add_argument('--control-resident', type=int, choices=range(3), default=0)
    args = parser.parse_args()
    print(report(args.folder, args.missing_serial, args.passes, args.control, args.private_index,
                 args.ahead, args.control_index, args.control_ahead,
                 args.resident, args.control_resident))
