"""Measure rotated segment-nine gaps outside rendering in a gaps30 capture."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re
from statistics import median, mean

from gpu_matrix import verified_frames
from gpu_slices import KINDS, segments
from harbour_frames import latency_rows
from route_trial import TARGETS, events


def parse(data, span, phase):
    records = data.split()
    expected = range(phase, span[2]+1, 4)
    if len(records) != len(expected):
        raise ValueError("incomplete gap rotation")
    result = []
    for pos, token in zip(expected, records):
        fields = tuple(map(int, token.split(",")))
        index, mask, calls, groups, copies, images, barriers, clears, ns = fields
        if (min(fields) < 0 or index != pos or mask >= 1 << len(KINDS) or
                bool(mask) != bool(calls) or mask.bit_count() > calls or (groups and not calls)):
            raise ValueError("invalid command counts or gap index")
        labels = [name for i,name in enumerate(KINDS) if mask & (1 << i)]
        if copies:
            labels.append("buffer")
        if images:
            labels.append("image")
        if clears:
            labels.append("color clear")
        category = " + ".join(labels) if labels else ("barrier only" if barriers else "unclassified")
        result.append((category, ns, barriers, calls, groups, copies, images, index == span[2]))
    for col, limit in ((1, span[0]), (3, span[4]), (5, span[5])):
        if sum(r[col] for r in result) > limit:
            raise ValueError("sample exceeds segment totals")
    return result


def analyze(frames, log):
    tagged = {}
    for kind, serial, data in re.findall(r"\b(gaps9|slices)=(\d+) (.+)", log):
        key = kind, int(serial)
        if key in tagged:
            raise ValueError("duplicate telemetry")
        tagged[key] = data
    bins = defaultdict(list)
    patterns = defaultdict(list)
    phases = Counter()
    spans, ordinary, sampled = [], [], []
    for frame in frames:
        if any(r["indexMode"] or r["direct"] for r in frame):
            raise ValueError("index trial active")
        if len(frame) != 3 or frame[-1]["draws"] < 2000:
            continue
        r = frame[-1]
        if r["frame"] % 5:
            ordinary.append(r["ns"])
            continue
        sn = r["serial"]
        phase = r["frame"] // 5 % 4
        span = segments(tagged.get(("slices", sn), ""), r["ns"])[-1]
        rows = parse(tagged.get(("gaps9", sn), ""), span, phase)
        for label, *values in rows:
            bins[label].append((phase, *values))
            ns, barriers, calls, groups, copies, images, tail = values
            patterns[label, calls, groups, copies, images, barriers, tail].append((phase, ns))
        phases[phase] += 1
        spans.append(span[0])
        sampled.append(r["ns"])
    if len(phases) != 4 or not ordinary:
        raise ValueError("need every phase and ordinary controls")
    # Give each rotation equal weight even if the frame-shape filter is uneven.
    estimates = {k:sum(r[1]/phases[r[0]] for r in v)/1e6 for k,v in bins.items()}
    lines = [f"Phases {dict(phases)} | slot 3 ms sampled {len(sampled)} {median(sampled)/1e6:.3f}"
             f" ordinary {len(ordinary)} {median(ordinary)/1e6:.3f}",
             f"Segment 9 mean {mean(spans)/1e6:.3f} ms | estimated gaps {sum(estimates.values()):.3f} ms",
             "Commands | samples | est ms/frame | median us | median barriers | median groups | tails"]
    for k in sorted(estimates, key=estimates.get, reverse=True):
        rows = bins[k]
        lines.append(f"{k} | {len(rows)} | {estimates[k]:.3f} | {median(r[1] for r in rows)/1e3:.2f}"
                     f" | {median(r[2] for r in rows):g} | {median(r[4] for r in rows):g}"
                     f" | {sum(r[-1] for r in rows)}")
    lines.append("Leading patterns by estimated time, including surrounding synchronization")
    lines.append("Commands | calls | groups | buffers | images | barriers | tail | samples | median us | est ms/frame")
    ranked = [(sum(ns/phases[p] for p,ns in rows)/1e6, key, rows)
              for key,rows in patterns.items()]
    for estimate,key,rows in sorted(ranked, reverse=True)[:12]:
        lines.append(" | ".join(map(str,key)) +
                     f" | {len(rows)} | {median(ns for p,ns in rows)/1e3:.2f} | {estimate:.3f}")
    return "\n".join(lines)


def report(folder, markers, missing=None):
    gaps = latency_rows((folder/"latency.txt").read_text())[0]
    log = (folder/"cost.log").read_text()
    frames = verified_frames(log, gaps[0][0], gaps[-1][1], missing)
    offset, changes, route, _ = events(markers.read_text().splitlines())
    if (route or sorted((key, state) for _,key,state in changes) !=
            sorted((key, "enabled=1") for key in TARGETS)
            or max(t-offset for t,_,_ in changes) >= gaps[0][0]):
        raise ValueError("expected stationary capture with both shader paths active")
    return analyze(frames,log)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("markers", type=Path)
    parser.add_argument("--missing-serial", type=int, help="split at one confirmed missing GPU record")
    args = parser.parse_args()
    print(report(args.folder, args.markers, args.missing_serial))
