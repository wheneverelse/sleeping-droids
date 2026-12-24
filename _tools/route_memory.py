"""I-045. Align the 30 FPS memory and resolve variants with two movement legs."""
import argparse
from math import ceil
from pathlib import Path
from statistics import median, mean

import gpu_gaps
import gpu_slices
from gpu_matrix import ordinary
from gpu_spans import select
from harbour_frames import latency_rows
from issue_timing import samples, validate
from route_pair import validate as validate_route
from route_trial import SECOND

MODES = {"base": (1, 0), "batch": (4, 0), "both": (4, 1)}


def verify(frames, name, *, private_index=False, rgba_override=None, require_copies=True):
    validate(frames)
    mode, rgba = MODES[name]
    if rgba_override is not None:
        rgba = int(rgba_override)
    expected = dict(rangeMode=mode, rgbaMode=rgba, indexMode=int(private_index),
                    fusedMode=1, directMode=3)
    if private_index and require_copies and not any(r.get('direct', 0) > 0 for f in frames for r in f):
        raise ValueError('no private indices used')
    for f in frames:
        for r in f:
            if not private_index and r.get('direct') != 0:
                raise ValueError('unexpected private index')
            if private_index:
                count, size = r.get('direct', -1), r.get('privateBytes', -1)
                if not 0 <= count*2 <= size <= count*16384 or size%2:
                    raise ValueError('invalid private index size')
            if any(r.get(k) != v for k, v in expected.items()):
                raise ValueError("unexpected path in " + name)
            if r.get("singleCalls", -1) < 0 or r.get("singleFast") != r["singleCalls"]:
                raise ValueError("invalid single range counts")
            if r.get("duplicateBytes", -1) < 0 or r.get("avoidedBytes") != (
                    r["duplicateBytes"] if mode == 4 else 0):
                raise ValueError("invalid overlap counts")
            for key, active in (("savedCalls", mode == 4), ("pairsFast", mode == 4),
                                ("rgba", rgba)):
                if r.get(key, -1) < 0 or (not active and r[key]):
                    raise ValueError("invalid " + key)


def phase(frames, gaps, name, start, end):
    durations = sorted((b-a)/1e6 for a,b,_ in gaps if start <= a and b <= end)
    if not durations or sum(durations)*1e6 < 0.9*(end-start):
        raise ValueError("insufficient presentation coverage")
    block = [f for f in frames if start <= f[0]['issue'] and f[-1]['issue'] <= end]
    eligible = [f for f in ordinary(block) if f is not block[0]]
    costs = [t[-1] for t in samples(block)]
    if not eligible or len(costs) != len(eligible):
        raise ValueError("no consecutive ordinary frames")
    rows = []
    for f, cost in zip(eligible, costs):
        row = dict(cost, offset=f[-1]['issue']-start, draws=tuple(r['draws'] for r in f))
        for k in ('uploads','bytes','breaks','avoidedBytes','rgba','pairsFast','fused','imageLoads','wideLoads'):
            row[k] = sum(r[k] for r in f)
        rows.append(row)
    for k in ('imageLoads','wideLoads','fused','pairsFast','rgba'):
        if (k == 'pairsFast' and name == 'base') or (k == 'rgba' and name != 'both'):
            continue
        if not any(r[k] for r in rows):
            raise ValueError("inactive " + k)
    text = (f"fps={1000/mean(durations):.2f} p95={durations[ceil(.95*len(durations))-1]:.2f} "
            f"max={max(durations):.2f} over50={sum(x>50 for x in durations)}/{len(durations)} "
            f"ordinary={len(rows)}/{len(block)} draws={median(sum(r['draws']) for r in rows):g} "
            f"cpu={median(r['threadCpu'] for r in rows)/1e6:.3f} "
            f"gpu={median(r['gpu'] for r in rows)/1e6:.3f} "
            f"MiB={mean(r['bytes'] for r in rows)/2**20:.2f} "
            f"avoidedMiB={mean(r['avoidedBytes'] for r in rows)/2**20:.2f} "
            f"rgba={mean(r['rgba'] for r in rows):.1f}")
    return text, rows


def read(folder, markers, name, late=False):
    _, times, _ = validate_route(markers.read_text(), True)
    gaps = latency_rows((folder/'latency.txt').read_text())[0]
    if not gaps or times[0]-3*SECOND < gaps[0][0] or times[-1] > gaps[-1][1]:
        raise ValueError("missing route coverage")
    gpu = (folder/'cost.log').read_text()
    frames = select(gpu, gaps[0][0], gaps[-1][1])
    verify(frames, name)
    if late:
        moving = [f for f in frames if any(times[i] <= f[0]['issue'] and
                  f[-1]['issue'] <= times[i+1] for i in (0, 2))]
        print(name, "moving frames", len(moving))
        print(gpu_slices.summarize(moving, gpu))
        print(gpu_gaps.analyze(moving, gpu))
    return {key: phase(frames, gaps, name, a, b) for key,a,b in (
        ('dock', times[0]-3*SECOND, times[0]), ('leg1', times[0], times[1]),
        ('leg2', times[2], times[3]))}


def match(control, trial, moving):
    """Match without replacement. Pass breaks and upload counts are outcomes."""
    choices = []
    for i, a in enumerate(control):
        for j, b in enumerate(trial):
            dt = abs(a['offset']-b['offset'])
            if moving and dt > SECOND//10:
                continue
            distance = max(abs(x-y) for x,y in zip(a['draws'], b['draws'], strict=True))
            if distance <= 10:
                choices.append((distance, dt, i, j))
    left, right = set(), set()
    for _, _, i, j in sorted(choices):
        if i not in left and j not in right:
            left.add(i)
            right.add(j)
            yield control[i], trial[j]


def compare(control, trial, moving):
    pairs = list(match(control, trial, moving))
    if len(pairs) < 30:
        return f"insufficient matches ({len(pairs)})"
    def change(key):
        return median(b[key]-a[key] for a,b in pairs)
    return (f"{len(pairs)} pairs cpu={change('threadCpu')/1e6:+.3f} "
            f"gpu={change('gpu')/1e6:+.3f} interval={change('interval')/1e6:+.3f} "
            f"uploads={change('uploads'):+.1f} breaks={change('breaks'):+.1f}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in MODES:
        parser.add_argument('--'+name, nargs=2, type=Path, metavar=('COST_FOLDER','MARKERS'))
    parser.add_argument('--late', action='store_true',
                        help='include GPU slices and segment 9 gaps strictly during movement')
    args = parser.parse_args()
    runs = {n: read(*getattr(args, n), n, args.late) for n in MODES if getattr(args, n)}
    if not runs:
        parser.error('at least one run required')
    for key in ('dock', 'leg1', 'leg2'):
        for name, run in runs.items():
            print(key, name, run[key][0])
        for a,b in [('base','batch'),('batch','both'),('base','both')]:
            if a in runs and b in runs:
                print(key, b+' minus '+a, compare(runs[a][key][1], runs[b][key][1], key!='dock'))
