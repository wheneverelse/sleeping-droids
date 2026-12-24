"""Align route30 selection and input markers with Android display and GPU time."""
import argparse
from collections import Counter
from decimal import Decimal
from math import ceil
from pathlib import Path
import re
from statistics import median

from gpu_compare import compare
from gpu_spans import select
from harbour_frames import latency_rows

SECOND = 1_000_000_000
TARGETS = {"7efb5ed4feac42b2", "e81e6c22e281a024"}


def events(lines):
    offsets, changes, route, creation = [], [], [], []
    for line in lines:
        if " E Harbour" not in line:
            continue
        stamp = int(Decimal(line.split()[0]) * SECOND)
        if "HarbourPresent:" in line:
            offsets.append(stamp - int(re.search(r"end=(\d+)", line)[1]))
        elif "HarbourLinear:" in line:
            shader, enabled = line.split("HarbourLinear:")[1].split()
            changes.append((stamp, shader, enabled))
        elif "HarbourRoute:" in line:
            route.append((stamp, line.split()[-1]))
        elif "HarbourCreate:" in line:
            creation.append(line.split("HarbourCreate:")[1].strip())
    if len(offsets) < 30:
        raise ValueError("insufficient presentation clock anchors")
    offset = int(median(offsets))
    if max(abs(x - offset) for x in offsets) > 10_000_000:
        raise ValueError("inconsistent presentation clock anchors")
    return offset, changes, route, creation


def markers(lines):
    offset, changes, route, creation = events(lines)
    if [v for _, v in route] != ["start", "end"]:
        raise ValueError("expected one complete forward input")
    start, stop = (t - offset for t, _ in route)
    if not 3.95 <= (stop-start)/SECOND <= 4.20:
        raise ValueError("unexpected input duration")
    for shader in TARGETS:
        if [v for _, h, v in changes if h == shader] != ["enabled=0", "enabled=1"]:
            raise ValueError("unexpected shader transitions")
    switches = [t-offset for t, h, v in changes if h in TARGETS and v == "enabled=1"]
    if max(switches) >= start or max(t for t, _, v in changes if v == "enabled=0")-offset >= min(switches):
        raise ValueError("overlapping phases")
    return min(switches), max(switches), start, stop, creation


def first_use(gaps, log, first):
    # Queue return and screen presentation are distinct observations.
    returns = [int(value) for value in re.findall(
        r"HarbourPresent: present=\d+ end=(\d+)", log)]
    result = []
    for label, intervals in (("queue return", zip(returns, returns[1:])),
                             ("display", ((x, y) for x, y, _ in gaps))):
        for x, y in intervals:
            if x <= first < y or (first <= x < first + SECOND and y - x > 50_000_000):
                result.append(f"{label} relative start={(x-first)/1e6:+.3f} ms "
                              f"interval={(y-x)/1e6:.3f} ms")
    return result


def analyze(folder, log):
    gaps, _ = latency_rows((folder/"latency.txt").read_text())
    gpu = (folder/"cost.log").read_text()
    first, last, start, stop, creation = markers(log.splitlines())
    if first < gaps[0][0]+2*SECOND or stop > gaps[-1][1] or start-last < 2*SECOND:
        raise ValueError("incomplete trial")
    result = list(creation) + first_use(gaps, log, first)
    rows = []
    for name, a, b in [
        ("generic", gaps[0][0], first-SECOND//4),
        ("switch", first-SECOND//4, last+SECOND),
        ("specialized", last+SECOND, start-SECOND//4),
        ("forward", start, stop),
    ]:
        times = sorted((y-x)/1e6 for x, y, _ in gaps if a <= x and y <= b)
        if not times:
            raise ValueError("no display intervals in " + name)
        fps = len(times)*1000/sum(times)
        result.append(f"{name} n={len(times)} fps={fps:.2f} p95={times[ceil(len(times)*.95)-1]:.3f} "
                      f"max={max(times):.3f} ms over50={sum(x>50 for x in times)}")
        if name in ("generic", "specialized"):
            frames = select(gpu, a, b)
            # No rotating timestamp slices in route30. Include every eligible frame.
            slot = [f[2] for f in frames if len(f)==3 and f[2]["draws"]>=2000]
            rows.append(slot)
            result.append(f"shapes={dict(Counter(map(len,frames)))} eligible={len(slot)}")
    if all(rows):
        changes = compare(*rows)
        result.append(f"matched={len(changes)} median={median(changes):+.3f} ms faster={sum(x<0 for x in changes)}")
    return "\n".join(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("markers", type=Path)
    args = parser.parse_args()
    print(analyze(args.folder, args.markers.read_text()))
