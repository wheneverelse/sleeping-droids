"""Verify actual shader selections and index use before comparing matrix30 windows."""
import argparse
import re
from collections import defaultdict
from itertools import groupby
from pathlib import Path
from statistics import median, mean

from gpu_experiment import MODES, ORDER
from gpu_spans import select
from harbour_frames import latency_rows
from index_trial import match_draws
from route_trial import events, SECOND, TARGETS


def windows(frames, changes):
    state = {}
    observed = []
    changes = iter(changes)
    change = next(changes, None)
    lookup = {bits: mode for mode, bits in MODES.items()}
    for f in frames:
        while change and change[0] <= f[0]["issue"]:
            _, shader, value = change
            if shader not in TARGETS or value not in ("enabled=0", "enabled=1"):
                raise ValueError("invalid shader marker")
            state[shader] = int(value[-1])
            change = next(changes, None)
        modes = {r["indexMode"] for r in f}
        if not modes <= {0, 1} or any(not r["indexMode"] and r["direct"] for r in f):
            raise ValueError("invalid index selection")
        if (len(modes) != 1 or state.keys() != TARGETS or len(set(state.values())) != 1
                or change and change[0] <= f[-1]["issue"]):
            observed.append((None, f))
        else:
            observed.append((lookup[next(iter(state.values())), modes.pop()], f))
    blocks = []
    for mode, group in groupby(observed, key=lambda x: x[0]):
        batch = [f for _, f in group]
        if mode is None:
            if len(batch) > 8:
                raise ValueError("prolonged mixed shader state")
            continue
        start = batch[0][0]["issue"] + SECOND // 2
        end = batch[-1][-1]["issue"] - SECOND // 2
        kept = [f for f in batch if start <= f[0]["issue"] and f[-1]["issue"] <= end]
        if len(kept) < 60 or (MODES[mode][1] and not all(any(r["direct"] for r in f) for f in kept)):
            raise ValueError("short window or unexercised index mode " + mode)
        blocks.append((mode, start, end, kept))
    if tuple(x[0] for x in blocks) != ORDER:
        raise ValueError("missing or unexpected mode transition")
    return blocks


def ordinary(frames):
    return [f for f in frames if len(f) == 3 and f[2]["draws"] >= 2000 and f[2]["frame"] % 5]


def verified_frames(log, start, end, missing=None):
    if missing is None:
        return select(log, start, end)
    # Explicit, audited exception for one dropped log line. Never interpolate.
    rows = [(int(s), int(t)) for s,t in re.findall(
        r"\bserial=(\d+) frame=\d+ close=\d+ issue=(\d+)", log) if start <= int(t) <= end]
    holes = [(a,b) for a,b in zip(rows, rows[1:]) if b[0] != a[0]+1]
    if len(holes) != 1 or (holes[0][0][0], holes[0][1][0]) != (missing-1, missing+1):
        raise ValueError("expected exactly the specified missing serial")
    a,b = holes[0]
    left = select(log, start, a[1])
    right = select(log, b[1], end)
    lo, hi = left[-1][0]["frame"]+1, right[0][0]["frame"]-1
    if not 0 <= hi-lo <= 1 or right[0][0]["issue"]-left[-1][-1]["issue"] > 200_000_000:
        raise ValueError("unexpected frame gap")
    print(f"Excluded frames {lo} through {hi} around missing serial {missing}")
    return left + right


def report(folder, markers, missing=None, passes=False):
    gaps = latency_rows((folder/"latency.txt").read_text())[0]
    log = (folder/"cost.log").read_text()
    frames = verified_frames(log, gaps[0][0], gaps[-1][1], missing)
    offset, changes, route, _ = events(markers.read_text().splitlines())
    if route:
        raise ValueError("expected stationary capture")
    grouped = defaultdict(list)
    for mode, start, end, kept in windows(frames, [(t-offset, h, v) for t,h,v in changes]):
        rows = ordinary(kept)
        if len(rows) < 30:
            raise ValueError("insufficient ordinary frames")
        grouped[mode].extend(rows)
        display = [b-a for a,b,_ in gaps if start <= a and b <= end]
        print(f"{mode} {start/SECOND:.3f} to {end/SECOND:.3f} s | {len(rows)} ordinary | "
              f"{SECOND/mean(display):.2f} FPS | over50 {sum(t>50e6 for t in display)} | "
              f"slot3 {median(f[2]['ns'] for f in rows)/1e6:.3f} ms | "
              f"breaks {mean(sum(r['breaks'] for r in f) for f in kept):.1f}")
    if passes:
        from gpu_passmap import analyze
        print(analyze(frames,log))
    for a,b in (("off","shaders"),("off","index"),("off","both"),
                ("shaders","both"),("index","both")):
        pairs = list(match_draws(grouped[a], grouped[b]))
        if len(pairs) < 30:
            raise ValueError("insufficient matched frames")
        delta = [median(y[i]["ns"]-x[i]["ns"] for x,y in pairs)/1e6 for i in range(3)]
        print(f"{b} minus {a} | {len(pairs)} pairs | median slot changes ms",
              *(f"{v:+.3f}" for v in delta))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("markers", type=Path)
    parser.add_argument("--missing-serial", type=int, help="split at one confirmed missing GPU record")
    parser.add_argument("--passes", action="store_true", help="include matrix30 pass ranking")
    args = parser.parse_args()
    report(args.folder, args.markers, args.missing_serial, args.passes)
