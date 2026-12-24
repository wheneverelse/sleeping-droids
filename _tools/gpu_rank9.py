"""I-070. Rank timed passes by pixel shader group with fixed depth and colour."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re
from statistics import median, mean

from gpu_eight import decode
from gpu_matrix import verified_frames
from gpu_nine import tags, verify_paths
from gpu_slices import segments
from harbour_frames import latency_rows
from route_pair import validate


def metadata(log, segment=9):
    chunks = defaultdict(list)
    for key, offset, text in re.findall(rf'\brank{segment}=(\d+) (\d+) (.+)', log):
        target = chunks[int(key)]
        if len(target) != int(offset) or not 1 <= len(text.split()) <= 40:
            raise ValueError('missing or duplicated rank chunk')
        target.extend(text.split())
    return chunks


def classify(token, draws, mask):
    a, b, extra, count, area, elements = token.split(',')
    if not all(re.fullmatch('[0-9a-f]{1,16}', x) for x in (a, b)):
        raise ValueError('invalid shader hash')
    a, b = int(a, 16), int(b, 16)
    extra, count, area, elements = map(int, (extra, count, area, elements))
    if (extra not in (0, 1) or not 0 <= count <= draws or min(area, elements) < 0
            or bool(count) != bool(mask & 4) or (mask == 4 and count != draws)
            or (mask != 4 and count and count == draws)
            or (b and (not a or a == b or count < 2))
            or (not count and any((a, b, extra, area, elements)))
            or (count and not (a or extra))):
        raise ValueError('invalid guest counts')
    if not count:
        return None
    if mask != 4:
        group = 'mixed families'
    elif extra:
        group = 'unresolved mix'
    elif b:
        group = '+'.join(f'{v:016x}' for v in sorted((a, b)))
    else:
        group = f'{a:016x}'
    return group, count, area, elements


def observations(raw, info, phase, span):
    entries = raw.split()
    if len(info) != len(entries) or len(entries) != len(range(phase, span[2], 4)):
        raise ValueError('incomplete pass metadata')
    if not entries:
        return
    # Validate against cumulative segment counters before attributing any time.
    list(decode(raw, phase, span))
    for line, token in zip(entries, info):
        _, _, _, draws, mask, _, ns = map(int, line.split(','))
        item = classify(token, draws, mask)
        if item:
            yield (*item, ns)


def estimate(rows, phases):
    # A missing shader in a sampled frame contributes zero to its phase.
    return sum(ns / phases[phase] for phase, _, _, _, ns in rows) / 1e6


def rank(label, frames, data, chunks):
    phases = Counter()
    groups = defaultdict(list)
    costs = []
    for f in frames:
        if len(f) != 3 or f[-1]['draws'] < 2000 or f[-1]['frame'] % 5:
            continue
        row = f[-1]
        serial, phase = row['serial'], row['frame'] // 5 % 4
        span = segments(data['slices', serial], row['ns'])[8]
        phases[phase] += 1
        costs.append(span[0])
        raw = data.get(('nine', serial), '')
        for name, count, area, elements, ns in observations(raw, chunks.get(serial, []), phase, span):
            groups[name].append((phase, count, area, elements, ns))
    yield f'{label} n={sum(phases.values())} phases={dict(sorted(phases.items()))}'
    if len(phases) < 4 or min(phases.values()) < 3:
        yield 'insufficient rotations'
        return
    if not groups:
        raise ValueError('no guest passes')
    total = sum(estimate(rows, phases) for rows in groups.values())
    yield f'segment mean={mean(costs)/1e6:.3f} ms, passes containing guest pixels={total:.3f} ms'
    yield 'group ms/frame hits/frame samples median_us median_draws median_area median_elements'
    for name, rows in sorted(groups.items(), key=lambda pair: -estimate(pair[1], phases)):
        hits = sum(1 / phases[r[0]] for r in rows)
        yield (f'{name} {estimate(rows, phases):.4f} {hits:.2f} {len(rows)} '
               f'{median(r[4] for r in rows)/1000:.2f} ' +
               ' '.join(f'{median(r[i] for r in rows):g}' for i in (1, 2, 3)))


def opening_prefix(log):
    # Bound archived streams before validation. New short captures already stop
    # at 30 seconds and must not be halved again.
    first = None
    kept = []
    for line in log.splitlines():
        hit = re.search(r'\bserial=\d+ frame=\d+ close=\d+ issue=(\d+)', line)
        if hit:
            issue = int(hit[1])
            if first is None:
                first = issue
            if issue - first > 30_000_000_000:
                break
        kept.append(line)
    return '\n'.join(kept)


def report(log, start, end, times=None, missing=None, extended=False):
    if times is None and not extended:
        log = opening_prefix(log)
    frames = verified_frames(log, start, end, missing)
    verify_paths(frames, 'combo')
    # Only the pass timestamps and slice boundaries participate in this analysis.
    # The separate texture journal is neither joined nor used for attribution.
    data, _ = tags('\n'.join(line for line in log.splitlines()
                             if 'slices=' in line or 'nine=' in line))
    chunks = metadata(log)
    if times is None:
        origin = frames[0][0]['issue']
        seconds = (frames[-1][-1]['issue'] - origin) / 1e9
        for lo in range(0, int(seconds)+1 if extended else 30, 30):
            label = f'route {lo}-{min(seconds, lo+30):.1f}s'
            group = [f for f in frames if lo*1e9 <= f[0]['issue']-origin
                     and f[-1]['issue']-origin < (lo+30)*1e9]
            if not group:
                continue
            ordinary = [f for f in group if len(f) == 3 and f[-1]['frame'] % 5]
            if ordinary:
                gpu = [sum(r['ns'] for r in f)/1e6 for f in ordinary]
                yield f'{label} ordinary={len(gpu)} median summed GPU={median(gpu):.3f} ms'
            yield from rank(label, group, data, chunks)
        return
    if times[0] - start < 15e9 or times[-1] > end:
        raise ValueError('incomplete route')
    dock = [f for f in frames if f[-1]['issue'] < times[0]]
    moving = [f for f in frames if any(a <= f[0]['issue'] and f[-1]['issue'] <= b
                                     for a, b in (times[:2], times[2:]))]
    for label, group in [('dock', dock), ('movement', moving)]:
        yield from rank(label, group, data, chunks)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--extended', action='store_true', help='report the halfway stream in separate 30s windows')
    mode.add_argument('--sensors', type=Path, help='route folder, omit to analyse the first 30 seconds of the opening')
    parser.add_argument('--missing-serial', type=int)
    args = parser.parse_args()
    if args.sensors:
        gaps = latency_rows((args.folder/'latency.txt').read_text())[0]
        _, times, _ = validate((args.sensors/'selection.log').read_text(), True)
        lines = report((args.folder/'cost.log').read_text(), gaps[0][0], gaps[-1][1],
                       times, args.missing_serial)
    else:
        lines = report((args.folder/'edges.log').read_text(), 0, 2**63-1,
                       missing=args.missing_serial, extended=args.extended)
    print(*lines, sep='\n')
