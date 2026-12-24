"""I-075. Count isolated Vulkan transfer sequences without moving copies."""
import argparse
from collections import Counter
from pathlib import Path
import re
from statistics import median

from gpu_edges import LATE_SHADERS
from gpu_matrix import verified_frames
from gpu_nine import verify_paths
from gpu_overlap import screens, window
from gpu_rank9 import opening_prefix
from harbour_frames import latency_rows
from route_pair import validate

REASONS = 'candidate passType attachment draws state barrier copy other paired'.split()


def packets(log):
    result = {}
    for serial, text in re.findall(r'\bpacket=(\d+) (.+)', log):
        key = int(serial)
        if key in result or len(text.split()) != 2:
            raise ValueError('duplicate or incomplete packet journal')
        result[key] = []
        for group in text.split():
            fields = group.split(',')
            if len(fields) != 11 or not re.fullmatch('[0-9a-f]{1,16}', fields[9]):
                raise ValueError('invalid packet metadata')
            reasons = list(map(int, fields[:9]))
            shader, hits = int(fields[9], 16), int(fields[10])
            if (min(reasons) < 0 or not 0 <= hits <= reasons[0]
                    or bool(hits) != bool(reasons[0]) or not hits and shader):
                raise ValueError('invalid packet counts')
            result[key].append((dict(zip(REASONS, reasons)), shader, hits))
    return result


def analyze(label, frames, data, journal):
    yield from window(label, frames, data)
    totals = [Counter(), Counter()]
    predecessors = [Counter(), Counter()]
    counts = []
    for f in frames:
        if len(f) != 3 or not f[-1]['frame'] % 5:
            continue
        candidates = 0
        for r in f:
            key = r['serial']
            if (key in data) != (key in journal):
                raise ValueError(f'missing packet or overlap group for {key}')
            if key not in data:
                continue
            for i, (reasons, shader, hits) in enumerate(journal[key]):
                if sum(reasons.values()) != data[key][i]['clear']:
                    raise ValueError('packet and address counts differ')
                totals[i].update(reasons)
                candidates += reasons['candidate']
                if hits:
                    predecessors[i][shader] += hits
        counts.append(candidates)
    yield f'{label} non-overlapping pairs per frame mean={sum(counts)/len(counts):.2f} median={median(counts):.1f}'
    for shader, total, prior in zip(LATE_SHADERS[1:], totals, predecessors):
        yield shader + ' ' + ' '.join(f'{k}={total[k]}' for k in REASONS)
        if total['candidate']:
            yield '  first vertex shader hits ' + ' '.join(
                f'{h:016x}={n}' for h, n in prior.most_common(5))
            yield f'  other vertex shaders={total["candidate"]-sum(prior.values())}'


def quick(folder, missing=None):
    log = opening_prefix((folder/'edges.log').read_text())
    frames = verified_frames(log, 0, 2**63-1, missing)
    verify_paths(frames, 'combo')
    if frames[-1][-1]['issue']-frames[0][0]['issue'] < 29e9:
        raise ValueError('short opening trace')
    yield from analyze('quick', frames, screens(log), packets(log))


def report(folder, sensors, missing=None):
    gaps = latency_rows((folder/'latency.txt').read_text())[0]
    log = (folder/'cost.log').read_text()
    frames = verified_frames(log, gaps[0][0], gaps[-1][1], missing)
    verify_paths(frames, 'combo')
    if any(r['privateBytes'] for f in frames for r in f):
        raise ValueError('unexpected private index activity')
    _, times, _ = validate((sensors/'selection.log').read_text(), True)
    if times[0]-gaps[0][0] < 15e9 or times[-1] > gaps[-1][1]:
        raise ValueError('incomplete route')
    data, journal = screens(log), packets(log)
    for label, start, end in [('dock', gaps[0][0], times[0]), ('leg1', *times[:2]), ('leg2', *times[2:])]:
        selected = [f for f in frames if start <= f[0]['issue'] and f[-1]['issue'] <= end]
        yield from analyze(label, selected, data, journal)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('sensors', type=Path, nargs='?', help='omit to read the opening 30 seconds')
    parser.add_argument('--missing-serial', type=int)
    args = parser.parse_args()
    lines = (report(args.folder, args.sensors, args.missing_serial) if args.sensors
             else quick(args.folder, args.missing_serial))
    print(*lines, sep='\n')
