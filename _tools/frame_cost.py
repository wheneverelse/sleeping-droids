"""Compare command thread work with Android presents from the same monotonic time window."""
import argparse
import math
import re
from pathlib import Path
from statistics import median
from harbour_frames import latency_rows

COSTS = ("draw", "copy", "query", "full", "fence", "pipe", "tex", "swap")
COUNTS = ("draws", "copies", "queries", "fulls", "bytes", "fences")
DETAIL_COSTS = ("cpu", "ring", "reg", "fast", "inv")
PHASE_COSTS = ("prim", "rt", "bind", "ranges", "lock", "upload", "opening", "submit", "replay", "queue")
PHASE_COUNTS = ("submits", "uploads", "requests")
DETAIL_COUNTS = ("rings", "regs", "fasts", "fastbytes", "misses", "invs", "invbytes")


def parse(text):
    frames = {}
    for line in text.splitlines():
        if not re.search(r"(?:^|HarbourCost\s*(?:\(\s*\d+\))?\s*:\s*)end=\d+", line.strip()):
            continue
        row = {k: int(v) for k, v in re.findall(r"(\w+)=(-?\d+)", line)}
        fields = ("end", "dt") + COSTS + COUNTS
        extra = ("seq",) + DETAIL_COSTS + DETAIL_COUNTS
        if any(k in row for k in extra):
            fields += extra
        if row.get("phases", 0) not in (0, 1):
            raise ValueError("invalid phase flag")
        if row.get("phases"):
            fields += PHASE_COSTS + PHASE_COUNTS + extra
        if any(k not in row or row[k] < (-1 if k == "cpu" else 0) for k in fields) or row["dt"] <= 0:
            raise ValueError("incomplete HarbourCost row")
        if row["end"] in frames and frames[row["end"]] != row:
            raise ValueError("conflicting HarbourCost rows")
        frames[row["end"]] = row
    return [frames[k] for k in sorted(frames)]


def summarize(rows, gaps=None):
    if gaps:
        rows = [r for r in rows if gaps[0][0] <= r["end"] - r["dt"]*1000
                and r["end"] <= gaps[-1][1]]
    if not rows:
        raise ValueError("no complete swap intervals in window")
    elapsed = sum(r["dt"] for r in rows)
    span = (rows[-1]["end"]-rows[0]["end"])/1000 + rows[0]["dt"]
    if any(b["end"] - a["end"] < b["dt"] * 1000 for a, b in zip(rows, rows[1:])):
        raise ValueError("overlapping swap intervals, check process and session")
    costs, counts = COSTS, COUNTS
    output = []
    if any("seq" in r for r in rows):
        if not all("seq" in r for r in rows) or any(
                b["seq"] <= a["seq"] for a, b in zip(rows, rows[1:])):
            raise ValueError("mixed sessions or probe versions")
        missing = rows[-1]["seq"] - rows[0]["seq"] + 1 - len(rows)
        output.append(f"Missing probe rows inside window: {missing}")
        costs += DETAIL_COSTS
        counts += DETAIL_COUNTS
    if any(r.get("phases") for r in rows):
        if not all(r.get("phases") for r in rows):
            raise ValueError("mixed phase coverage")
        costs += PHASE_COSTS
        counts += PHASE_COUNTS
    output += [f"{len(rows)} swaps over {span/1e6:.3f}s, coverage {100*elapsed/span:.1f}%, "
              f"{1e6*len(rows)/elapsed:.2f} swaps/s in recorded intervals",
              "Inclusive wall ms per swap (nested, do not add) | median | p95 | fraction"]
    for field in ("dt",) + costs:
        values = sorted(r[field] for r in rows)
        if values[0] < 0:
            output.append(f"{field:10} N/A")
            continue
        output.append(f"{field:10} {median(values)/1000:9.3f} {values[math.ceil(.95*len(values))-1]/1000:9.3f} {100*sum(values)/elapsed:6.1f}%")
    output.append("Mean per swap  " + "  ".join(f"{k} {sum(r[k] for r in rows)/len(rows):.2f}" for k in counts))
    output.append("Totals  " + "  ".join(f"{k} {sum(r[k] for r in rows)}" for k in counts))
    if gaps:
        window = gaps[-1][1] - gaps[0][0]
        output.append(f"{len(gaps)} display intervals, {1e9*len(gaps)/window:.2f} presented FPS, "
                      f"{100000*elapsed/window:.1f}% display window covered by complete swaps")
    return "\n".join(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--latency", type=Path)
    parser.add_argument("--tail", type=int)
    args = parser.parse_args()
    try:
        rows = parse(args.log.read_text())
        if args.tail:
            rows = rows[-args.tail:]
        print(summarize(rows, latency_rows(args.latency.read_text())[0] if args.latency else None))
    except (ValueError, OSError) as error:
        parser.error(str(error))
