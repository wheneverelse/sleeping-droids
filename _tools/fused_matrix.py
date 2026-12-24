"""Compare I-038 fused resolves or I-039 RGBA8 resolves with lighting fusion enabled."""
import argparse
from collections import defaultdict
from itertools import groupby
from pathlib import Path
from statistics import mean, median

from direct_matrix import DURATION, TRIM, total_change, total_ns
from gpu_gaps import parse
from gpu_matrix import ordinary, verified_frames
from gpu_slices import KINDS, segments
from harbour_frames import latency_rows
from index_trial import match_draws
from loader_matrix import gap_records
from route_trial import SECOND, TARGETS, events

ORDER = (0, 1, 0, 1, 0)
COUNTERS = ("imageLoads", "wideLoads", "fused")
RGBA_COUNTERS = COUNTERS + ("rgba",)
PATTERNS = {9944: "dump+copy", 13200: "fused"}
RGBA_GROUPS = (8272, 16544, 13200, 21472, 26400)
RGBA_WARNING = ("Warning: gap samples are grouped by workgroup total across dispatch tags. "
                "8272 can include depth, 16544 can be mixed and 13200 can include lighting. "
                "Combined totals can include multiple dispatches. These gaps cannot be "
                "attributed to RGBA8 alone.")


def windows(frames, rgba8=False, *, draw=False):
    counters = COUNTERS + ("samples",) if draw else RGBA_COUNTERS if rgba8 else COUNTERS
    switch = counters[-1]
    mode_key = "drawMode" if draw else switch + "Mode"
    rows = [r for f in frames for r in f]
    for r in rows:
        mode = r.get(mode_key)
        if draw and (r.get("rgbaMode") != 0 or r.get("rgba") != 0 or r.get("fusedMode") != 1):
            raise ValueError("unexpected resolve mode during draw sampling")
        if rgba8 and r.get("fusedMode") != 1:
            raise ValueError("expected fusedMode=1 throughout RGBA8 capture")
        if mode not in (0, 1) or r.get("directMode") != 3:
            raise ValueError(f"invalid {switch} or direct mode")
        if r.get("indexMode") != 0 or r.get("direct") != 0:
            raise ValueError("invalid index selection")
        for key in counters:
            if r.get(key, -1) < 0:
                raise ValueError(f"missing or invalid {key}")
        if not mode and r[switch]:
            raise ValueError(f"{switch} dispatch while disabled")
    runs = [(mode, list(group)) for mode, group in groupby(rows, lambda r: r[mode_key])]
    if tuple(mode for mode, _ in runs) != ORDER:
        raise ValueError(f"missing or unexpected {switch} switch")
    blocks = []
    for i, (mode, run) in enumerate(runs):
        first, last = run[0]["issue"], run[-1]["issue"]
        # The capture can include extra off time before and after the cycle.
        if i == 0:
            first = max(first, last - DURATION)
        elif i == len(runs) - 1:
            last = min(last, first + DURATION)
        if abs(last - first - DURATION) > SECOND // 2:
            raise ValueError(f"expected a 6 s {switch} window")
        start, end = first + TRIM, last - TRIM
        kept = [f for f in frames if start <= f[0]["issue"] and f[-1]["issue"] <= end]
        controls = ordinary(kept)
        if len(kept) < 60 or len(controls) < 30:
            raise ValueError("insufficient ordinary frames")
        for key in counters:
            if (mode or key != switch) and not any(r[key] for f in controls for r in f):
                raise ValueError(f"unexercised {key} in window {i+1}")
        blocks.append((mode, start, end, kept))
    return blocks


def target_gaps(frames, tagged, rgba8=False):
    samples = {groups: [] for groups in (RGBA_GROUPS if rgba8 else PATTERNS)}
    if tagged is None:
        return samples
    for frame in frames:
        r = frame[-1]
        if len(frame) != 3 or r["draws"] < 2000 or r["frame"] % 5:
            continue
        sn = r["serial"]
        span = segments(tagged.get(("slices", sn), ""), r["ns"])[-1]
        gaps = parse(tagged.get(("gaps9", sn), ""), span, r["frame"] // 5 % 4)
        for label, ns, _, calls, groups, _, _, _ in gaps:
            if rgba8:
                if groups in samples:
                    samples[groups].append(ns)
                continue
            tags = label.split(" + ")
            # Fused dispatches use the resolve copy tag (0), without a dump (3).
            if ((groups == 9944 and calls == 2 and KINDS[0] in tags and KINDS[3] in tags)
                    or (groups == 13200 and calls == 1 and KINDS[0] in tags)):
                samples[groups].append(ns)
    return samples


def gap_summary(groups, samples, rgba8=False, available=True):
    value = f"{median(samples)/1e3:.2f} us (n={len(samples)})" if samples else "unavailable"
    if rgba8:
        if available and not samples:
            value += " (n=0)"
        return f"{groups} groups median gap {value}"
    return f"{PATTERNS[groups]} {groups} groups median gap {value}"


def comparison(label, control, trial):
    pairs = list(match_draws(control, trial))
    if len(pairs) < 30:
        raise ValueError(f"insufficient draw matches for {label}")
    slots = [median(y[i]["ns"] - x[i]["ns"] for x, y in pairs)/1e6 for i in range(3)]
    return (f"{label} | {len(pairs)} pairs | sum {total_change(pairs):+.3f} ms | "
            "median slot changes ms " + " ".join(f"{v:+.3f}" for v in slots))


def report(folder, markers, missing=None, rgba8=False):
    gaps = latency_rows((folder / "latency.txt").read_text())[0]
    if not gaps:
        raise ValueError("no display intervals")
    log = (folder / "cost.log").read_text()
    frames = verified_frames(log, gaps[0][0], gaps[-1][1], missing)
    offset, changes, route, _ = events(markers.read_text().splitlines())
    if (route or sorted((key, state) for _, key, state in changes) !=
            sorted((key, "enabled=1") for key in TARGETS)
            or max(t-offset for t, _, _ in changes) >= gaps[0][0]):
        raise ValueError("expected stationary capture with both shaders enabled")

    tagged = gap_records(log)
    grouped = defaultdict(list)
    pooled = defaultdict(list)
    lines = [RGBA_WARNING] if rgba8 else []
    counters = RGBA_COUNTERS if rgba8 else COUNTERS
    mode_key = counters[-1] + "Mode"
    blocks = windows(frames, rgba8)
    controls = []
    for mode, start, end, kept in blocks:
        rows = ordinary(kept)
        controls.append(rows)
        grouped[mode].extend(rows)
        display = [b-a for a, b, _ in gaps if start <= a and b <= end]
        if not display:
            raise ValueError("no complete display intervals")
        slots = " ".join(f"{median(r['ns'] for r in slot)/1e6:.3f}" for slot in zip(*rows))
        loads = " ".join(f"{key}={sum(r[key] for f in rows for r in f)}" for key in counters)
        lines.append(f"{mode_key}={mode} {start/SECOND:.3f} to {end/SECOND:.3f} s | "
                     f"{SECOND/mean(display):.2f} FPS | {len(rows)} ordinary | "
                     f"{loads} | median slots ms {slots} | "
                     f"median sum {median(map(total_ns, rows))/1e6:.3f} ms | "
                     f"over 50 ms {sum(t > 50_000_000 for t in display)}/{len(display)}")
        for groups, samples in target_gaps(kept, tagged, rgba8).items():
            pooled[mode, groups].extend(samples)
            if not rgba8 or samples or (tagged is not None and groups not in (21472, 26400)):
                lines.append("  " + gap_summary(groups, samples, rgba8))
        if rgba8 and tagged is None:
            lines.append("  gap telemetry unavailable")
    for (mode, groups), samples in pooled.items():
        if rgba8 and not samples and groups in (21472, 26400):
            continue
        lines.append(f"overall {mode_key}={mode} | " + gap_summary(groups, samples, rgba8, tagged is not None))
    lines.append(comparison("overall on minus off", grouped[0], grouped[1]))
    for i in (1, 3):
        for j in (i - 1, i + 1):
            lines.append(comparison(f"window {i+1} minus {j+1}", controls[j], controls[i]))
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("markers", type=Path)
    parser.add_argument("--rgba8", action="store_true", help="compare I-039 rgbaMode windows")
    parser.add_argument("--missing-serial", type=int, help="one confirmed missing GPU record")
    args = parser.parse_args()
    print(report(args.folder, args.markers, args.missing_serial, rgba8=args.rgba8))
