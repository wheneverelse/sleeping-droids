"""Estimate per-ordinal Vulkan intervals for the 48-pair stationary dock workload."""
import argparse
from collections import defaultdict
from pathlib import Path
import re
from statistics import median

from gpu_spans import select
from harbour_frames import latency_rows


def analyze(frames, log):
    tagged = defaultdict(dict)
    for line in log.splitlines():
        match = re.search(r"\bresolve=(\S+)", line)
        if not match:
            continue
        serial, ordinal, segment, fmt, x, y, groups, dump, copy = map(int, match[1].split(","))
        if (ordinal in tagged[serial] or not 0 <= ordinal < 48 or not 1 <= segment <= 9
                or min(x, y, groups) <= 0 or min(fmt, dump, copy) < 0):
            raise ValueError("invalid or duplicate pair")
        tagged[serial][ordinal] = (segment, fmt, x, y, groups, dump, copy)
    samples, controls = [], []
    buckets = defaultdict(list)
    for frame in frames:
        if len(frame) != 3 or frame[2]["draws"] < 2000:
            continue
        row = frame[2]
        if row["frame"] % 5:
            controls.append(row["ns"])
            continue
        pairs = tagged[row["serial"]]
        if set(pairs) != set(range(row["frame"] // 5 % 12, 48, 12)):
            raise ValueError("incomplete or unexpected rotation")
        if sum(r[-2]+r[-1] for r in pairs.values()) > row["ns"]:
            raise ValueError("pair intervals exceed submission")
        samples.append(row["ns"])
        for ordinal, data in pairs.items():
            buckets[ordinal].append(data)
    if len(buckets) != 48 or not controls:
        raise ValueError("need a full rotation and controls")
    lines = [f"Slot 3 ms | sampled {len(samples)} {median(samples)/1e6:.3f}"
             f" | ordinary {len(controls)} {median(controls)/1e6:.3f}"]
    totals = defaultdict(lambda: [0., 0.])
    for i, batch in sorted(buckets.items()):
        dump, copy = (median(r[k] for r in batch)/1e3 for k in (-2, -1))
        keys = {r[:5] for r in batch}
        category = str(batch[0][1]) if len({r[1] for r in batch}) == 1 else "mixed"
        segment = str(batch[0][0]) if len({r[0] for r in batch}) == 1 else "mixed"
        for key in ("all", "format "+category, "segment "+segment):
            totals[key][0] += dump
            totals[key][1] += copy
        lines.append(f"{i:2} n={len(batch)} variants={len(keys)} first={batch[0][:5]}"
                     f" dump={dump:.2f} copy={copy:.2f} us")
    for key, (dump, copy) in totals.items():
        lines.append(f"{key} | summed medians ms dump {dump/1000:.3f} copy {copy/1000:.3f}")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    log = (folder/"cost.log").read_text()
    gaps, _ = latency_rows((folder/"latency.txt").read_text())
    print(analyze(select(log, gaps[0][0], gaps[-1][1]), log))
