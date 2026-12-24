"""I-049. Estimate segment 8 gap and render-pass time from four rotations."""
from collections import Counter
import re
from statistics import mean

from gpu_slices import KINDS, segments

FAMILIES = ('unknown', 'no pixel shader', 'guest pixel', 'gamma', 'color to depth',
            'color to color', 'depth to depth', 'depth to color', 'color to stencil',
            'depth to stencil', 'color + host depth', 'depth + host depth',
            'color + copied depth', 'depth + copied depth')


def labels(mask, names):
    return ' + '.join(name for i, name in enumerate(names) if mask & (1 << i))


def decode(data, phase, span):
    rows = data.split()
    if not rows or len(rows) != len(range(phase, span[2], 4)):
        raise ValueError('incomplete segment 8 rotation')
    draws = dispatches = copies = elapsed = 0
    for row in rows:
        mask, n, c, d, families, gap, render = map(int, row.split(','))
        if (min(mask, n, c, d, families, gap, render) < 0 or mask >> len(KINDS)
                or families >> len(FAMILIES) or mask.bit_count() > n
                or families.bit_count() > d or bool(n) != bool(mask)
                or bool(d) != bool(families)):
            raise ValueError('invalid command counts')
        draws += d
        dispatches += n
        copies += c
        elapsed += gap + render
        gap_name = labels(mask, KINDS)
        if c:
            gap_name = (gap_name + ' + ' if gap_name else '') + 'buffer copy'
        yield 'gap', gap_name or 'no dispatch or buffer copy', gap
        yield 'pass', labels(families, FAMILIES) or 'zero draws', render
    if draws > span[1] or dispatches > span[4] or copies > span[5] or elapsed > span[0]:
        raise ValueError('sample exceeds segment 8 totals')


def analyze(frames, log):
    tagged = {}
    for kind, serial, data in re.findall(r'\b(eight|slices|break8)=(\d+) (.+)', log):
        key = kind, int(serial)
        if key in tagged:
            raise ValueError('duplicate segment record')
        tagged[key] = data
    phases = Counter()
    costs = Counter()
    counts = Counter()
    spans = []
    breaks = []
    for frame in frames:
        if len(frame) != 3 or frame[2]['draws'] < 2000 or frame[2]['frame'] % 5:
            continue
        row = frame[2]
        serial = row['serial']
        phase = row['frame'] // 5 % 4
        span = segments(tagged.get(('slices', serial), ''), row['ns'])[7]
        if 'break8=' in log:
            breaks.append(break_counts(tagged.get(('break8', serial), ''), span[2]))
        spans.append(span[0])
        phases[phase] += 1
        for kind, name, ns in decode(tagged.get(('eight', serial), ''), phase, span):
            costs[phase, kind, name] += ns
            counts[kind, name] += 1
    if len(phases) != 4:
        raise ValueError('missing segment 8 phase')
    lines = [f'Segment 8 mean {mean(spans)/1e6:.3f} ms, phases {dict(phases)}']
    for kind in ('gap', 'pass'):
        estimates = [(sum(costs[p, k, name]/phases[p] for p in phases)/1e6, name)
                     for k, name in counts if k == kind]
        lines.append(f'{kind} estimate {sum(v for v, _ in estimates):.3f} ms')
        for ms, name in sorted(estimates, reverse=True):
            lines.append(f'  {ms:.3f} ms {counts[kind,name]:4d} samples {name}')
    if breaks:
        lines.append(f'Mean longest target run {mean(b[0] for b in breaks):.2f}')
        lines.append('group total same upload otherCopy dispatch image barrier sameUploadOnly contiguous')
        for i, key in enumerate(('all', 'target', 'adjacent')):
            totals = [sum(col) for col in zip(*(b[1][i] for b in breaks))]
            lines.append(key + ' ' + ' '.join(map(str, totals)))
    return '\n'.join(lines)


def break_counts(text, passes):
    fields = list(map(int, text.split()))
    if len(fields) != 28 or min(fields) < 0:
        raise ValueError('incomplete break record')
    longest = fields[0]
    groups = [fields[i:i+9] for i in (1, 10, 19)]
    if (groups[0][0] != passes or not (longest <= groups[1][0])
            or bool(longest) != bool(groups[1][0])
            or groups[2][0] > max(0, groups[1][0]-1)
            or groups[2][0] < max(0, longest-1)
            or any(not a >= b >= c for a,b,c in zip(*groups))
            or any(max(r) > r[0] or not min(r[1], r[2]) >= r[7] >= r[8] for r in groups)):
        raise ValueError('inconsistent break counts')
    return longest, groups
