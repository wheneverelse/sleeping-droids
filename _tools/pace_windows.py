"""Summarize display, buffer readiness and queue spacing without assuming frame IDs."""
import argparse
from collections import Counter
from pathlib import Path
from statistics import median

from gpu_spans import present_rows
from harbour_frames import latency_rows
from route_pair import cadence, validate


def summarize(gaps, tick, hz=30):
    if not gaps or tick <= 0 or hz <= 0:
        raise ValueError("need a display window and positive refresh period and cap")
    budget = round(1e9 / (hz * tick))
    if not budget or abs(budget*tick - 1e9/hz) > tick/10:
        raise ValueError("display period is not a near-integer subdivision of cap")
    spans = Counter()
    early = late = missing = 0
    for start, end, ready in gaps:
        if end <= start or (ready is not None and ready > end):
            raise ValueError("invalid display timing")
        periods = round((end-start)/tick)
        spans[periods] += 1
        if periods <= budget:
            continue
        if ready is None:
            missing += 1
        elif ready <= start + (budget-1)*tick:
            early += 1
        else:
            late += 1
    return dict(sorted(spans.items())), (early, late, missing)


def report(folder, markers):
    raw = (folder/"latency.txt").read_text()
    tick = int(raw.splitlines()[0])
    gaps = latency_rows(raw)[0]
    cost = (folder/"cost.log").read_text()
    _, times, _ = validate(markers.read_text(), True)
    if times[0] < gaps[0][0]+3_000_000_000 or times[-1] > gaps[-1][1]:
        raise ValueError("incomplete movement capture")
    print("Maximum intervals ms | submission %.3f queue %.3f GPU span %.3f display %.3f"
          % cadence(gaps, cost))
    print("Display cycles, then late intervals by readiness (early, later, unknown)")
    for name, a, b in [("all", gaps[0][0], gaps[-1][1]),
                       ("dock", times[0]-3_000_000_000, times[0]),
                       ("leg1", times[0], times[1]), ("leg2", times[2], times[3])]:
        window = [(x,y,r) for x,y,r in gaps if a <= x and y <= b]
        counts, readiness = summarize(window, tick)
        returns = present_rows(cost, window)
        durations = [y-x for x,y,_ in window]
        print(f"{name} {len(window)} intervals {len(returns)} returns "
              f"{1e9*len(window)/sum(durations):.2f} FPS {counts} {readiness}")
    for label, part in [("first 8s", [g for g in gaps if g[1] <= gaps[0][0]+8_000_000_000]),
                        ("remainder", [g for g in gaps if g[0] >= gaps[0][0]+8_000_000_000])]:
        spacing = [b[2]-a[2] for a,b in zip(part, part[1:]) if a[2] and b[2]]
        if spacing:
            print(f"{label} median ready spacing {median(spacing)/1e6:.3f} ms "
                  f"over50 display {sum(y-x>50_000_000 for x,y,_ in part)}/{len(part)}")
    for i, (x,y,r) in enumerate(gaps):
        if y-x > 50_000_000:
            wait = "unknown" if r is None else f"{(y-r)/1e6:.2f}"
            print(f"gap {i} from leg1 {(x-times[0])/1e9:+.3f}s "
                  f"duration {(y-x)/1e6:.2f}ms ready lead {wait}ms")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("markers", type=Path)
    args = parser.parse_args()
    report(args.folder, args.markers)
