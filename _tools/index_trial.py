"""I-030 stationary A/B/A and movement windows on the same APK."""
import argparse
from itertools import groupby
from pathlib import Path
from statistics import median, mean

from gpu_spans import select
from harbour_frames import latency_rows
from route_pair import validate
from route_trial import SECOND


def phases(frames):
    for frame in frames:
        for r in frame:
            if not {"indexMode", "direct", "privateBytes", "breaks"} <= r.keys():
                raise ValueError("missing index telemetry")
            if (r["indexMode"] not in (0, 1) or
                    (not r["indexMode"] and r["direct"]) or
                    not 2*r["direct"] <= r["privateBytes"] <= 16384*r["direct"] or
                    r["privateBytes"] % 2):
                raise ValueError("invalid private index counts")
    # A submission begun before the new game frame can straddle the switch.
    clean = [f for f in frames if len({r["indexMode"] for r in f}) == 1]
    if len(frames) - len(clean) > 3:
        raise ValueError("too many mixed frames")
    groups = [(k, list(v)) for k, v in groupby(clean, lambda f: f[0]["indexMode"])]
    if [k for k, _ in groups] != [0, 1, 0, 1]:
        raise ValueError("expected off/on/off/on")
    if not any(r["direct"] for f in groups[1][1] for r in f):
        raise ValueError("no eligible dock draws")
    return [v for k, v in groups]


def describe(label, frames, gaps, start, end):
    selected = [f for f in frames if start <= f[0]["issue"] and f[-1]["issue"] <= end]
    display = [b-a for a,b,_ in gaps if start <= a and b <= end]
    common = [f for f in selected if len(f) == 3]
    if len(common) < 30 or not display:
        raise ValueError("short window " + label)
    print(f"{label} {start/SECOND:.3f} to {end/SECOND:.3f} s | "
          f"{len(common)}/{len(selected)} three submissions | "
          f"{SECOND/mean(display):.2f} FPS | over 50 ms {sum(x>50e6 for x in display)}")
    fields = ("draws", "direct", "privateBytes", "uploads", "breaks", "passes")
    print("  means", *(f"{k}={mean(sum(r[k] for r in f) for f in selected):.1f}" for k in fields))
    print("  slot medians ms", *(f"{median(f[i]['ns'] for f in common)/1e6:.3f}" for i in range(3)))
    return common


def match_draws(control, trial, tolerance=10):
    """Match without replacement. Pass count is an outcome of this trial."""
    remaining = list(trial)
    for a in control:
        if not remaining:
            return

        def distance(b):
            return max(abs(x["draws"] - y["draws"]) for x, y in zip(a, b, strict=True))

        best = min(remaining, key=distance)
        if distance(best) <= tolerance:
            remaining.remove(best)
            yield a, best


def report(folder, markers):
    gaps = latency_rows((folder/"latency.txt").read_text())[0]
    frames = select((folder/"cost.log").read_text(), gaps[0][0], gaps[-1][1])
    groups = phases(frames)
    _, times, _ = validate(markers.read_text(), True)
    stationary = []
    for i, group in enumerate(groups[:3]):
        # Trim switches and the validation screenshot near the end of B.
        stationary.append(describe(
            ("A1", "B", "A2")[i], group, gaps, group[0][0]["issue"] + SECOND//2,
            group[-1][-1]["issue"] - (2*SECOND if i == 1 else SECOND//2)))
    pairs = list(match_draws(stationary[0] + stationary[2], stationary[1]))
    if not pairs:
        raise ValueError("no draw-matched frames")
    print(f"{len(pairs)} draw-matched pairs, median on minus off")
    for slot in range(3):
        print(f"slot {slot+1}", *(f"{key}={median(b[slot][key]-a[slot][key] for a,b in pairs)}"
                                for key in ("ns", "breaks", "passes", "uploads", "bytes")))
    if groups[3][0][0]["issue"] > times[0]:
        raise ValueError("movement started before final switch")
    for i in (0, 2):
        describe(f"leg{i//2+1}", groups[3], gaps, times[i], times[i+1])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("markers", type=Path)
    args = parser.parse_args()
    report(args.folder, args.markers)
