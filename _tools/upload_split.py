"""Offline screen for upload-associated costs in a single stationary phase capture."""
import argparse
from pathlib import Path
from statistics import median

from frame_cost import parse
from harbour_frames import latency_rows


def metrics(row):
    remainder = row["submit"] - row["replay"] - row["queue"]
    if remainder < 0:
        raise ValueError("nested timings exceed submission time")
    return [row["uploads"], row["draws"], row["dt"]/1000,
            row["replay"]/1000, remainder/1000, row["submit"]/1000]


def describe(rows):
    return " ".join(f"{median(column):9.2f}" for column in zip(*map(metrics, rows)))


def split(rows, gaps, submits=4):
    begin, end = gaps[0][0], gaps[-1][1]
    full = [r for r in rows if begin <= r["end"] - r["dt"]*1000 and r["end"] <= end]
    if not full or not all(r.get("phases") for r in full):
        raise ValueError("need complete phase-enabled swaps")
    if any(b["seq"] != a["seq"]+1 or b["end"] - a["end"] < b["dt"]*1000
           for a,b in zip(full, full[1:])):
        raise ValueError("missing, mixed or overlapping swaps")
    same = [r for r in full if r["submits"] == submits]
    ranked = sorted(same, key=lambda r: r["uploads"])
    n = len(ranked)//4
    if not n or ranked[n-1]["uploads"] == ranked[-n]["uploads"]:
        raise ValueError("insufficient upload variation for distinct quartiles")
    low, high = ranked[:n], ranked[-n:]
    lines = [f"{len(same)}/{len(full)} swaps with {submits} submission calls, {n} per tail",
             "Median       uploads     draws   swap_ms replay_ms   rest_ms submit_ms",
             "Low       "+describe(low), "High      "+describe(high)]
    # Disjoint adjacent pairs avoid reusing one slow frame across comparisons.
    pairs = []
    for a,b in zip(full[::2],full[1::2]):
        if a["submits"] != submits or b["submits"] != submits:
            continue
        if abs(a["draws"]-b["draws"]) > 10 or abs(a["uploads"]-b["uploads"]) < 200:
            continue
        lo,hi = sorted([a,b], key=lambda r:r["uploads"])
        pairs.append([y-x for x,y in zip(metrics(lo),metrics(hi))])
    if pairs:
        lines.append("Paired Δ  "+" ".join(f"{median(c):9.2f}" for c in zip(*pairs)))
        lines.append(f"Replay longer on higher-upload swap in {sum(p[3]>0 for p in pairs)}/{len(pairs)} adjacent pairs")
    else:
        lines.append("No qualifying adjacent pairs")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path, nargs="+")
    parser.add_argument("--submits", type=int, default=4)
    args = parser.parse_args()
    for folder in args.capture:
        try:
            print(folder.name)
            print(split(parse((folder/"cost.log").read_text()),
                        latency_rows((folder/"latency.txt").read_text())[0], args.submits))
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
