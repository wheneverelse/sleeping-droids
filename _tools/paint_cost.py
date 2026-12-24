"""Join HarbourPaint rows to a single SurfaceFlinger latency window."""
import argparse
from bisect import bisect_right
from math import ceil
from pathlib import Path
import re
from statistics import median
from harbour_frames import latency_rows

PHASES = ("fence", "init", "pace", "acquire", "draw", "present")


def analyze(log, gaps):
    start, stop = gaps[0][0], gaps[-1][1]
    groups = {k: [] for k in ("open", "publish", "consume", "end")}
    for line in log.splitlines():
        row = {k: int(v) for k, v in re.findall(r"(\w+)=(-?\d+)", line)}
        for key in groups:
            if key in row and start < row[key] <= stop:
                groups[key].append(row)
    opened, pubs, reads, ends = groups.values()
    if not all(groups.values()) or len({r["depth"] for r in opened}) != 1:
        raise ValueError("no samples or mixed depths")
    if any(b["guest"] != a["guest"] + 1 for a, b in zip(pubs, pubs[1:])):
        raise ValueError("guest gap or changed paint mode")
    if any(r["result"] not in (0, 1000001003) for r in ends):
        raise ValueError("failed presentation")
    fresh = sum(r["fresh"] for r in reads)
    missed = sum(r["replaced"] for r in pubs)
    if abs(len(pubs)-fresh-missed) > 1 or abs(len(reads)-len(ends)) > 1:
        raise ValueError("incomplete mailbox or paint sequence")
    sent = [r["publish"] for r in pubs if not r["merged"]]
    starts = [r["end"]-1000*sum(r[k] for k in PHASES) for r in ends]
    # Time since the latest unmerged publication, including UI dispatch.
    delays = [(t-sent[i-1])/1000 for t in starts if (i := bisect_right(sent, t))]
    lines = [f"Depth {opened[0]['depth']} | outputs {len(pubs)} | replaced {missed} | "
             f"requests merged {len(pubs)-len(sent)} | fresh {fresh}/{len(reads)} | "
             f"presents {len(ends)} | display {len(gaps)}"]
    def report(key, values):
        if not values:
            return
        values = sorted(values)
        lines.append(f"{key:10s} {median(values)/1000:7.3f} "
                     f"{values[ceil(.95*len(values))-1]/1000:7.3f} "
                     f"{sum(values)/len(values)/1000:7.3f}")
    lines.append("ms           median     p95    mean")
    report("guestWait", [r["wait"] for r in opened])
    report("toPaint", delays)
    for k in PHASES:
        report(k, [r[k] for r in ends])
    if "setup" in ends[0]:
        parts = ("setup", "ui", "prep", "lock", "submit", "signal")
        for r in ends:
            if abs(sum(r[k] for k in parts)-r["draw"]) > len(parts):
                raise ValueError("paint breakdown differs from total")
        lines.append("Inside draw")
        for k in parts:
            report(k, [r[k] for r in ends])
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("latency", type=Path)
    args = parser.parse_args()
    try:
        print(analyze(args.log.read_text(), latency_rows(args.latency.read_text())[0]))
    except (ValueError, KeyError, OSError) as exc:
        parser.error(str(exc))
