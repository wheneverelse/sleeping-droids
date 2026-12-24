"""Summarize nonblocking HarbourGPU timestamp pairs in one display window."""
import argparse
from collections import Counter
import math
from pathlib import Path
import re
from statistics import median
from harbour_frames import latency_rows


def select(text, start, end):
    rows = []
    for line in text.splitlines():
        if "serial=" not in line:
            continue
        row = {k:int(v) for k,v in re.findall(r"(\w+)=(-?\d+)", line)}
        if not {"serial","frame","close","issue","ns","draws","passes","small","large"} <= row.keys():
            raise ValueError("partial GPU row")
        if start <= row["issue"] <= end:
            rows.append(row)
    if any(b["serial"] != a["serial"]+1 or b["issue"] < a["issue"]
           or b["frame"] != a["frame"]+a["close"] for a,b in zip(rows,rows[1:])):
        raise ValueError("missing submission or inconsistent frame sequence")
    if any(r["ns"] < 0 or r["close"] not in (0,1) or r["small"]+r["large"] > r["passes"]
           or min(r.values()) < 0 for r in rows):
        raise ValueError("unavailable timestamp or invalid count")
    fields = {"uploads", "bytes", "breaks", "resumed", "tiny"}
    if any(fields.intersection(r) for r in rows):
        for r in rows:
            if (not fields.issubset(r) or r["breaks"] > min(r["passes"], r["uploads"])
                    or max(r["resumed"], r["tiny"]) > r["breaks"]):
                raise ValueError("partial or inconsistent upload counts")
    # Require both host boundaries inside the display window.
    boundaries = [i for i,r in enumerate(rows) if r["close"]]
    if len(boundaries) < 2:
        raise ValueError("no complete frames")
    return [rows[a+1:b+1] for a,b in zip(boundaries,boundaries[1:])]


def matched_slots(frames, size, index):
    # Disjoint chronological pairs. Do not bridge a change of submission shape.
    for a, b in zip(frames[::2], frames[1::2]):
        if len(a) != size or len(b) != size:
            continue
        lo, hi = sorted((a[index], b[index]), key=lambda row: row["passes"])
        extra = hi["passes"] - lo["passes"]
        if extra >= 50 and abs(hi["draws"] - lo["draws"]) <= 10:
            yield lo, hi


def contrast(frames, size, index):
    return [(hi["passes"] - lo["passes"], (hi["ns"] - lo["ns"]) / 1e6)
            for lo, hi in matched_slots(frames, size, index)]


def summarize(frames):
    shape = Counter(map(len,frames))
    size, count = shape.most_common(1)[0]
    group = [f for f in frames if len(f)==size]
    lines = [f"{len(frames)} complete frames | submissions per frame {dict(shape)}",
             f"Most common shape only ({count} frames). GPU spans may overlap.",
             "Slot    Median ms    p95 ms   draws   passes   <=4 draws   >=32 draws"]
    for index, slot in enumerate(zip(*group),1):
        times = sorted(r["ns"]/1e6 for r in slot)
        counts = [median(r[k] for r in slot) for k in ("draws","passes","small","large")]
        lines.append(f"{index:4} {median(times):12.3f} {times[math.ceil(.95*count)-1]:9.3f} "
                     + " ".join(f"{n:8.1f}" for n in counts))
    if "breaks" in group[0][0]:
        keys = ("bytes", "breaks", "resumed", "tiny")
        means = [sum(r[k] for f in frames for r in f)/len(frames) for k in keys]
        lines.append(f"All complete frames | means | {means[0]/1024:.1f} KiB requested"
                     f" | {means[1]:.1f} breaks | {means[2]:.1f} same target | {means[3]:.1f} small breaks")
        lines.append("Slot    Uploads   KiB requested   Breaks   Same target   <=16 KiB breaks (medians)")
        for index, slot in enumerate(zip(*group), 1):
            counts = [median(r[k] for r in slot) for k in ("uploads", "bytes", "breaks", "resumed", "tiny")]
            counts[1] /= 1024
            lines.append(f"{index:4} " + " ".join(f"{n:11.1f}" for n in counts))
    totals = [sum(r[k] for f in frames for r in f) for k in ("passes","small","large")]
    if totals[0]:
        lines.append(f"All tracked passes | <=4 guest draws {100*totals[1]/totals[0]:.2f}% | "
                     f">=32 guest draws {100*totals[2]/totals[0]:.2f}%")
    lines.append("Disjoint adjacent pairs with <=10 draw difference and >=50 pass difference")
    for idx in range(size):
        pairs = contrast(frames, size, idx)
        if pairs:
            passes, elapsed = zip(*pairs)
            lines.append(f"Slot {idx+1} | longer {sum(t>0 for t in elapsed)}/{len(pairs)}"
                         f" | median extra passes {median(passes):g} | median delta {median(elapsed):+.3f} ms")
            if "breaks" in group[0][0]:
                matched = list(matched_slots(frames, size, idx))
                def delta(field):
                    return median(hi[field] - lo[field] for lo, hi in matched)
                lines.append(f"  Median paired changes | breaks {delta('breaks'):+g}"
                             f" | same target {delta('resumed'):+g} | <=16 KiB {delta('tiny'):+g}"
                             f" | requested KiB {delta('bytes') / 1024:+.1f}")
    return "\n".join(lines)


def present_rows(text, gaps):
    """Compare queue returns with display intervals. Guest counts are samples."""
    start, end = gaps[0][0], gaps[-1][1]
    rows = []
    for line in text.splitlines():
        if "present=" not in line:
            continue
        row = dict((k, int(v)) for k, v in re.findall(r"(\w+)=(-?\d+)", line))
        if not {"present", "end", "guest", "result", "us"} <= row.keys():
            raise ValueError("partial presentation row")
        if start < row["end"] <= end:
            rows.append(row)
    if len(rows) < 2:
        raise ValueError("no complete presentation interval")
    if any(b["present"] != a["present"] + 1 or b["end"] < a["end"]
           or b["guest"] < a["guest"] for a, b in zip(rows, rows[1:])):
        raise ValueError("missing or reordered presentation")
    return rows


def presentation(text, gaps):
    rows = present_rows(text, gaps)
    costs = sorted(r["us"] for r in rows)
    repeated = sum(a["guest"] == b["guest"] for a, b in zip(rows, rows[1:]))
    return (f"{len(rows)} queue returns | results {dict(Counter(r['result'] for r in rows))}"
            f" | guest delta {rows[-1]['guest'] - rows[0]['guest']} | repeated samples {repeated}"
            f" | display intervals {len(gaps)} | queue lock + present us median {median(costs):g}"
            f" p95 {costs[math.ceil(.95 * len(costs)) - 1]}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log",type=Path)
    parser.add_argument("latency",type=Path)
    args = parser.parse_args()
    try:
        gaps = latency_rows(args.latency.read_text())[0]
        log = args.log.read_text()
        print(summarize(select(log, gaps[0][0], gaps[-1][1])))
        if "present=" in log:
            print(presentation(log, gaps))
    except (ValueError,OSError) as exc:
        parser.error(str(exc))
