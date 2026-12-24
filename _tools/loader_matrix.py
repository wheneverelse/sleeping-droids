"""Compare stationary I-034 loader windows using observed GPU dispatches."""
import argparse
import re
from collections import defaultdict
from itertools import groupby
from pathlib import Path
from statistics import mean, median

from gpu_gaps import parse
from gpu_matrix import ordinary, verified_frames
from gpu_slices import segments
from harbour_frames import latency_rows
from index_trial import match_draws
from route_trial import SECOND, TARGETS, events

ORDER = (0, 1, 3, 2, 0, 2, 3, 1, 0)
LOADS = ((1, "loads64"), (2, "loads32"))
TRIM = SECOND // 2


def windows(frames):
    rows = [r for f in frames for r in f]
    for r in rows:
        mode = r.get("loaderMode")
        if mode not in range(4) or r.get("indexMode") != 0 or r.get("direct") != 0:
            raise ValueError("invalid loader mode or index selection")
        for bit, key in LOADS:
            if key not in r or r[key] < 0 or (r[key] and not mode & bit):
                raise ValueError(f"missing or inconsistent {key}")
    runs = [(mode, list(group)) for mode, group in groupby(rows, lambda r: r["loaderMode"])]
    if tuple(mode for mode, _ in runs) != ORDER:
        raise ValueError("missing or unexpected loader switch")
    blocks = []
    for i, (mode, run) in enumerate(runs):
        first, last = run[0]["issue"], run[-1]["issue"]
        # The capture can include extra generic time before and after the cycle.
        if i in (0, len(runs)-1):
            if i == 0:
                first = max(first, last - 4.5 * SECOND)
            else:
                last = min(last, first + 4.5 * SECOND)
        if not 4 * SECOND <= last - first <= 5 * SECOND:
            raise ValueError("expected a 4.5 s loader window")
        start, end = first + TRIM, last - TRIM
        kept = [f for f in frames if start <= f[0]["issue"] and f[-1]["issue"] <= end]
        controls = ordinary(kept)
        if len(kept) < 60 or len(controls) < 30:
            raise ValueError("insufficient ordinary frames")
        for bit, key in LOADS:
            if mode & bit and not any(r[key] for f in controls for r in f):
                raise ValueError(f"unexercised {key} in mode {mode}")
        blocks.append((mode, start, end, kept))
    return blocks


def gap_records(log):
    if "gaps9=" not in log:
        return None
    tagged = {}
    for kind, serial, data in re.findall(r"\b(gaps9|slices)=(\d+) (.*)", log):
        key = kind, int(serial)
        if key in tagged:
            raise ValueError("duplicate telemetry")
        tagged[key] = data
    return tagged


def target_gaps(frames, tagged, image_copies=None):
    samples = {2727: [], 836: []}
    if tagged is None:
        return samples
    for f in frames:
        r = f[-1]
        if len(f) != 3 or r["draws"] < 2000 or r["frame"] % 5:
            continue
        sn = r["serial"]
        span = segments(tagged.get(("slices", sn), ""), r["ns"])[-1]
        gaps = parse(tagged.get(("gaps9", sn), ""), span, r["frame"] // 5 % 4)
        for label, ns, _, _, groups, _, images, _ in gaps:
            if "texture load" in label.split(" + ") and groups in samples:
                samples[groups].append(ns)
                if image_copies is not None:
                    image_copies.setdefault(groups, []).append(images)
    return samples


def report(folder, markers, missing=None):
    gaps = latency_rows((folder / "latency.txt").read_text())[0]
    log = (folder / "cost.log").read_text()
    frames = verified_frames(log, gaps[0][0], gaps[-1][1], missing)
    offset, changes, route, _ = events(markers.read_text().splitlines())
    if (route or sorted((key, state) for _, key, state in changes) !=
            sorted((key, "enabled=1") for key in TARGETS)
            or max(t-offset for t, _, _ in changes) >= gaps[0][0]):
        raise ValueError("expected stationary capture with both shaders enabled")

    tagged = gap_records(log)
    grouped = defaultdict(list)
    lines = []
    for mode, start, end, kept in windows(frames):
        rows = ordinary(kept)
        grouped[mode].extend(rows)
        display = [b-a for a, b, _ in gaps if start <= a and b <= end]
        if not display:
            raise ValueError("no complete display intervals")
        slots = " ".join(f"{median(r['ns'] for r in slot)/1e6:.3f}" for slot in zip(*rows))
        counts = " ".join(f"{key}={sum(r[key] for f in rows for r in f)}" for _, key in LOADS)
        lines.append(f"mode {mode} {start/SECOND:.3f} to {end/SECOND:.3f} s | "
                     f"{SECOND/mean(display):.2f} FPS | {len(rows)} ordinary | "
                     f"{counts} | median slots ms {slots}")
        for groups, samples in target_gaps(kept, tagged).items():
            value = f"{median(samples)/1e3:.2f} us (n={len(samples)})" if samples else "unavailable"
            lines.append(f"  {groups} groups median gap {value}")
    for a, b in ((0, 1), (0, 2), (0, 3), (1, 3), (2, 3)):
        pairs = list(match_draws(grouped[a], grouped[b]))
        if len(pairs) < 30:
            raise ValueError("insufficient draw matches")
        delta = [median(y[i]["ns"] - x[i]["ns"] for x, y in pairs)/1e6 for i in range(3)]
        lines.append(f"mode {b} minus {a} | {len(pairs)} pairs | median slot changes ms "
                     + " ".join(f"{v:+.3f}" for v in delta))
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("markers", type=Path)
    parser.add_argument("--missing-serial", type=int, help="one confirmed missing GPU record")
    args = parser.parse_args()
    print(report(args.folder, args.markers, args.missing_serial))
