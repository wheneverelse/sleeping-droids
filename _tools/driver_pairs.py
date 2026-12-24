"""Exploratory comparison of two I-015 captures. No driver identification inferred."""
import argparse
from pathlib import Path
from statistics import median
from gpu_spans import select, present_rows
from collections import Counter
import math
from harbour_frames import latency_rows


def cadence(log, gaps, period):
    # Compare distributions only. Queue return does not imply screen delivery.
    rows = present_rows(log, gaps)
    queue = sorted((b["end"]-a["end"])/1e6 for a, b in zip(rows, rows[1:]))
    display = sorted(b-a for a,b,_ in gaps)
    ticks = Counter(round(d/period) for d in display)
    return (f"p95 interval ms | queue returns {queue[math.ceil(.95*len(queue))-1]:.2f}"
            f" | display {display[math.ceil(.95*len(display))-1]/1e6:.2f}"
            f" | nearest refresh counts {dict(sorted(ticks.items()))}")


def read(folder):
    latency = (folder / "latency.txt").read_text()
    gaps, _ = latency_rows(latency)
    log = (folder / "cost.log").read_text()
    frames = select(log, gaps[0][0], gaps[-1][1])
    if not all("bytes" in r for f in frames for r in f):
        raise ValueError("need upload counts from I-014 or later")
    halves = (gaps[:len(gaps)//2], gaps[len(gaps)//2:])
    if not halves[0]:
        raise ValueError("too few intervals")
    rates = [1e9 * len(h) / (h[-1][1] - h[0][0]) for h in halves]
    print(f"{folder.name} | first and second half FPS {rates[0]:.2f}, {rates[1]:.2f}")
    print(cadence(log, gaps, int(latency.strip().splitlines()[0])))
    return [f for f in frames if len(f) == 3]


def match(control, trial, slot):
    """Match in control order. Ignore timings when choosing the closest unused row."""
    available = [f[slot] for f in trial]
    for frame in control:
        a = frame[slot]
        choices = []
        for i, b in enumerate(available):
            passes = abs(a["passes"] - b["passes"])
            draws = abs(a["draws"] - b["draws"])
            volume = abs(a["bytes"] - b["bytes"])
            if passes <= 10 and draws <= 10 and volume <= 256 * 1024:
                choices.append((passes, draws, volume, i))
        if choices:
            yield a, available.pop(min(choices)[-1])


def compare(control, trial):
    print(f"Three-submission frames | control {len(control)} | trial {len(trial)}")
    for slot in (1, 2):
        pairs = list(match(control, trial, slot))
        if not pairs:
            print(f"Slot {slot+1} | no close pairs")
            continue
        deltas = [(b["ns"] - a["ns"]) / 1e6 for a, b in pairs]
        print(f"Slot {slot+1} | trial shorter {sum(d < 0 for d in deltas)}/{len(pairs)}"
              f" | median paired change {median(deltas):+.3f} ms")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control", type=Path)
    parser.add_argument("trial", type=Path)
    args = parser.parse_args()
    try:
        compare(read(args.control), read(args.trial))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
