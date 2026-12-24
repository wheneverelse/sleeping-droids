"""Compare stationary direct loads for I-035 (RGBA8) or I-036 (RGBA8 and RGBA16)."""
import argparse
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path
from statistics import mean, median

from loader_matrix import gap_records, target_gaps
from gpu_matrix import ordinary, verified_frames
from harbour_frames import latency_rows
from index_trial import match_draws
from route_trial import SECOND, TARGETS, events

ORDER = (0, 1, 0, 1, 0)
LABELS = ("generic", "on")
WIDE_ORDER = (0, 2, 3, 1, 0, 1, 3, 2, 0)
WIDE_LABELS = ("generic", "RGBA8", "RGBA16", "RGBA8 + RGBA16")
LOADS = ((1, "imageLoads"), (2, "wideLoads"))
COMPARISONS = ((2, 0), (3, 1), (1, 0), (3, 0))
DURATION = 6 * SECOND
TRIM = SECOND // 2


def windows(frames, wide=False):
    order = WIDE_ORDER if wide else ORDER
    counters = LOADS if wide else LOADS[:1]
    rows = [r for f in frames for r in f]
    for r in rows:
        mode = r.get("directMode")
        if mode not in order or r.get("indexMode") != 0 or r.get("direct") != 0:
            raise ValueError("invalid direct mode or index selection")
        for bit, key in counters:
            loads = r.get(key)
            if loads is None or loads < 0 or (loads and not mode & bit):
                raise ValueError(f"missing or inconsistent {key}")
    runs = [(mode, list(group)) for mode, group in groupby(rows, lambda r: r["directMode"])]
    if tuple(mode for mode, _ in runs) != order:
        raise ValueError("missing or unexpected direct switch")
    blocks = []
    for i, (mode, run) in enumerate(runs):
        first, last = run[0]["issue"], run[-1]["issue"]
        # The capture can include extra generic time before and after the cycle.
        if i == 0:
            first = max(first, last - DURATION)
        elif i == len(runs) - 1:
            last = min(last, first + DURATION)
        if abs(last - first - DURATION) > SECOND // 2:
            raise ValueError("expected a 6 s direct window")
        start, end = first + TRIM, last - TRIM
        kept = [f for f in frames if start <= f[0]["issue"] and f[-1]["issue"] <= end]
        controls = ordinary(kept)
        if len(kept) < 60 or len(controls) < 30:
            raise ValueError("insufficient ordinary frames")
        for bit, key in counters:
            if mode & bit and not any(r[key] for f in controls for r in f):
                raise ValueError(f"unexercised {key} in direct mode {mode}")
        blocks.append((mode, start, end, kept))
    return blocks


def total_ns(frame):
    # Sum GPU query durations only. This excludes idle time between submissions.
    return sum(r["ns"] for r in frame)


def total_change(matches):
    return median(total_ns(b) - total_ns(a) for a, b in matches) / 1e6


def wide_changes(blocks):
    # The central generic window closes the first cycle and opens the second.
    for label, cycle in (("overall", blocks), ("first half", blocks[:5]),
                         ("second half", blocks[4:])):
        grouped = defaultdict(list)
        for mode, _, _, kept in cycle:
            grouped[mode].extend(ordinary(kept))
        for trial, control in COMPARISONS:
            pairs = list(match_draws(grouped[control], grouped[trial]))
            name = f"{label} | mode {trial} minus {control}"
            if len(pairs) < 30:
                raise ValueError(f"insufficient draw matches for {name}")
            yield (f"{name} | {len(pairs)} pairs | matched median change in summed GPU time "
                   f"{total_change(pairs):+.3f} ms")


def report(folder, markers, missing=None, wide=False):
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
    lines = []
    blocks = windows(frames, wide)
    labels = WIDE_LABELS if wide else LABELS
    for mode, start, end, kept in blocks:
        rows = ordinary(kept)
        grouped[mode].extend(rows)
        display = [b-a for a, b, _ in gaps if start <= a and b <= end]
        if not display:
            raise ValueError("no complete display intervals")
        slots = " ".join(f"{median(r['ns'] for r in slot)/1e6:.3f}" for slot in zip(*rows))
        loads = f"imageLoads={sum(r['imageLoads'] for f in rows for r in f)}"
        if wide:
            loads += f" wideLoads={sum(r['wideLoads'] for f in rows for r in f)}"
        lines.append(f"mode {mode} ({labels[mode]}) {start/SECOND:.3f} to {end/SECOND:.3f} s | "
                     f"{SECOND/mean(display):.2f} FPS | {len(rows)} ordinary | "
                     f"{loads} | median slots ms {slots} | "
                     f"median sum {median(map(total_ns, rows))/1e6:.3f} ms | "
                     f"over 50 ms {sum(t > 50_000_000 for t in display)}/{len(display)}")
        image_copies = {}
        for groups, samples in target_gaps(kept, tagged, image_copies).items():
            value = f"{median(samples)/1e3:.2f} us (n={len(samples)})" if samples else "unavailable"
            if samples:
                counts = Counter(image_copies[groups])
                value += " | image copies per gap " + ", ".join(
                    f"{n} ({count} samples)" for n, count in sorted(counts.items()))
            lines.append(f"  {groups} groups median gap {value}")
    if wide:
        lines.extend(wide_changes(blocks))
        return "\n".join(lines)
    pairs = list(match_draws(grouped[0], grouped[1]))
    if len(pairs) < 30:
        raise ValueError("insufficient draw matches")
    delta = [median(y[i]["ns"] - x[i]["ns"] for x, y in pairs)/1e6 for i in range(3)]
    lines.append(f"on minus generic | {len(pairs)} pairs | median slot changes ms "
                 + " ".join(f"{v:+.3f}" for v in delta))
    lines.append(f"matched median change in summed GPU time {total_change(pairs):+.3f} ms")
    # Compare each trial against both neighbours to expose drift over the session.
    for i in (1, 3):
        for j in (i - 1, i + 1):
            adjacent = list(match_draws(ordinary(blocks[j][3]), ordinary(blocks[i][3])))
            change = f"{total_change(adjacent):+.3f} ms" if len(adjacent) >= 30 else "unavailable"
            lines.append(f"window {i+1} minus {j+1} | {len(adjacent)} pairs | sum {change}")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("markers", type=Path)
    parser.add_argument("--wide", action="store_true", help="analyze the nine I-036 windows")
    parser.add_argument("--missing-serial", type=int, help="one confirmed missing GPU record")
    args = parser.parse_args()
    print(report(args.folder, args.markers, args.missing_serial, wide=args.wide))
