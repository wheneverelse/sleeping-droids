"""Compare two fixed shader choices at launch and during timed forward input."""
import argparse
from math import ceil
from pathlib import Path
import re
from statistics import median

from gpu_compare import compare
from gpu_spans import present_rows, select
from harbour_frames import latency_rows
from route_trial import SECOND, TARGETS, events, first_use

MODIFICATIONS = {"7efb5ed4feac42b2": 0x40000000001f, "e81e6c22e281a024": 0x400000000001}


def validate(log, enabled):
    offset, changes, route, creation = events(log.splitlines())
    if sorted((h, v) for _, h, v in changes) != sorted(
            (h, f"enabled={int(enabled)}") for h in TARGETS):
        raise ValueError("unexpected shader selections, inspect fallback")
    if [label for _, label in route] != ["start", "end"] * 2:
        raise ValueError("expected two complete movement intervals")
    times = [t-offset for t, _ in route]
    if times[1] >= times[2] or any(not 3.95 <= (times[i+1]-times[i])/SECOND <= 4.20
                                    for i in (0, 2)):
        raise ValueError("inconsistent movement timing")
    costs = {}
    for message in creation:
        match = re.fullmatch(r"(\w+) mod=([0-9a-f]{16}) dynamic=1 result=0 us=(\d+)", message)
        if (not match or match[1] not in MODIFICATIONS or match[1] in costs or
                int(match[2], 16) != (MODIFICATIONS[match[1]] | (int(enabled) << 63))):
            raise ValueError("unexpected pipeline creation, check logs")
        costs[match[1]] = int(match[3])
    if set(costs) != TARGETS:
        raise ValueError("missing target pipelines")
    if max(t-offset for t, _, _ in changes) >= times[0]:
        raise ValueError("late shader selection")
    return min(t for t, _, _ in changes)-offset, times, costs


def cadence(gaps, gpu):
    """Report separate maxima. Submission GPU spans may overlap."""
    frames = select(gpu, gaps[0][0], gaps[-1][1])
    ends = [row["end"] for row in present_rows(gpu, gaps)]
    issues = [frame[-1]["issue"] for frame in frames]
    def longest(times):
        if len(times) < 2:
            raise ValueError("too few frame boundaries")
        return max(b-a for a, b in zip(times, times[1:]))/1e6
    return (longest(issues), longest(ends), max(row["ns"] for f in frames for row in f)/1e6,
            max(b-a for a, b, _ in gaps)/1e6)


def report(boot, folder, log, enabled):
    first, times, costs = validate(log, enabled)
    startup = latency_rows((boot/"latency.txt").read_text())[0]
    if not startup[0][0] <= first < startup[-1][1]-SECOND:
        raise ValueError("first use outside startup capture")
    print("specialized" if enabled else "generic", costs, "total us", sum(costs.values()))
    print(*first_use(startup, log, first), sep="\n")
    gaps = latency_rows((folder/"latency.txt").read_text())[0]
    gpu = (folder/"cost.log").read_text()
    if times[0]-gaps[0][0] < 3*SECOND or times[-1] > gaps[-1][1]:
        raise ValueError("capture misses part of route")
    print("route maxima ms: closing submission spacing %.3f, queue return spacing %.3f,"
          " individual GPU span %.3f, display %.3f" % cadence(gaps, gpu))
    samples = {}
    for name, a, b in [("dock", times[0]-3*SECOND, times[0]),
                       ("leg1", times[0], times[1]), ("leg2", times[2], times[3])]:
        durations = sorted((y-x)/1e6 for x, y, _ in gaps if a <= x and y <= b)
        if not durations:
            raise ValueError("no presentation samples")
        frames = select(gpu, a, b)
        slots = [f[2] for f in frames if len(f)==3 and f[2]["draws"]>=2000]
        samples[name] = [dict(slot, offset=slot["issue"]-a) for slot in slots]
        print(f"{name} intervals={len(durations)} fps={len(durations)*1000/sum(durations):.2f}"
              f" p95={durations[ceil(len(durations)*.95)-1]:.3f} max={max(durations):.3f} ms"
              f" over50={sum(x>50 for x in durations)} eligible={len(slots)}/{len(frames)}")
    return samples


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for mode in ("generic", "specialized"):
        parser.add_argument(mode, nargs=3, type=Path, metavar="PATH",
                            help="boot folder, route folder, epoch log")
    args = parser.parse_args()
    base, trial = [report(boot, folder, path.read_text(), enabled)
                   for enabled, (boot, folder, path) in enumerate((args.generic, args.specialized))]
    for phase in base:
        try:
            # For moving legs require submission times within 100 ms of the same input.
            tolerance = None if phase == "dock" else SECOND//10
            differences = compare(base[phase], trial[phase], max_offset_ns=tolerance)
        except ValueError:
            print(phase, "no matching submissions")
            continue
        print(f"{phase} matched={len(differences)} median={median(differences):+.3f} ms "
              f"faster={sum(t < 0 for t in differences)}")
