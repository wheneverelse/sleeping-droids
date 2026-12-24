"""Estimate command-thread phase costs from I-041 randomized draw samples."""
import argparse
from pathlib import Path
from statistics import mean

from fused_matrix import windows
from gpu_matrix import ordinary, verified_frames
from harbour_frames import latency_rows
from issue_timing import samples, validate

PHASES = 'setup primitive sampler texture target pipeline dynamic binding emit'.split()
FIELDS = ['attempts', 'samples', 'copies', 'clockCpu', 'copyCpu'] + [p+'Cpu' for p in PHASES]


def estimate(rows):
    totals = {k: sum(r[k] for r in rows) for k in FIELDS}
    n, count = totals['samples'], len(rows)
    if n < 100:
        raise ValueError('too few sampled draws')
    clock = totals['clockCpu'] / (n + totals['copies'])
    scale = totals['attempts'] / n / count / 1e6
    # Some draws exit early, so subtracting one clock read per stage per
    # sample gives a conservative estimate. Also report raw elapsed CPU.
    costs = {p: max(0, totals[p+'Cpu'] - clock*n)*scale for p in PHASES}
    costs['copy'] = max(0, totals['copyCpu'] - clock*totals['copies'])/count/1e6
    raw = sum(totals[p+'Cpu'] for p in PHASES)*scale + totals['copyCpu']/count/1e6
    return n, clock, costs, raw


def analyze(frames):
    validate(frames)
    previous = None
    for f in frames:
        for i, r in enumerate(f):
            if any(r.get(k, -1) < 0 for k in FIELDS) or r['samples'] > r['attempts']:
                raise ValueError('missing or invalid draw counters')
            if not r.get('drawMode') and any(r[k] for k in FIELDS):
                # The first draw can open the frame. Its attempt is counted
                # before BeginSubmission reads the switch. Trimmed out below.
                if not (i == 0 and previous == 1 and r['attempts'] == 1
                        and not any(r[k] for k in FIELDS if k != 'attempts')):
                    raise ValueError('nonzero disabled counters')
            previous = r.get('drawMode')
    lines = []
    active = []
    for mode, _, _, block in windows(frames, draw=True):
        intervals = list(samples(block))
        if not intervals:
            raise ValueError('no consecutive frames')
        cpu = mean(s[-1]['remainderCpu'] for s in intervals)/1e6
        lines.append(f'mode={mode} frames={len(intervals)} remaining CPU={cpu:.3f} ms')
        if mode:
            ordinary_rows = ordinary(block)
            active.extend(ordinary_rows)
            parts = [estimate(rows)[2] for rows in zip(*ordinary_rows)]
            totals = {k: sum(p[k] for p in parts) for k in parts[0]}
            lines.append('  estimated CPU ms/frame ' +
                         ' '.join(f'{k}={v:.3f}' for k,v in totals.items()))
    for i, rows in enumerate(zip(*active), 1):
        n, clock, costs, raw = estimate(rows)
        lines.append(f'slot {i} samples={n} clock={clock:.1f} ns raw={raw:.3f} ms ' +
                     ' '.join(f'{k}={v:.3f}' for k,v in costs.items()))
    return '\n'.join(lines)


def report(folder):
    gaps = latency_rows((folder / 'latency.txt').read_text())[0]
    if not gaps:
        raise ValueError('no display intervals')
    log = (folder / 'cost.log').read_text()
    return analyze(verified_frames(log, gaps[0][0], gaps[-1][1]))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    print(report(parser.parse_args().folder))
