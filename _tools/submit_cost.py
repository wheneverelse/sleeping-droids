"""Pair complete I-010 swap and guest samples with a single BLAST window."""
import argparse
import re
from pathlib import Path
from statistics import median, mean

from frame_cost import parse
from harbour_frames import latency_rows

STEPS = "setup close caches flush sparse reset begin execute endbuf queue tail".split()
COUNTS = ("buffers breaks restarts dynamic commands draws barriers copies passes binds "
          "pipelines dispatches ends indices").split()


def read_detail(text):
    details = {}
    guest = []
    for line in text.splitlines():
        if "HarbourSubmit:" in line:
            fields = dict(re.findall(r"(\w+)=([\d,]+)", line))
            if not all(key in fields for key in ["end", *STEPS, *COUNTS]):
                raise ValueError("incomplete submission record")
            entry = {k: int(fields[k]) for k in COUNTS}
            entry["mode"] = int(fields.get("mode", 0))
            if entry["mode"] not in (0, 1):
                raise ValueError("invalid mode")
            for k in STEPS:
                entry[k], entry[k+"_cpu"] = map(int, fields[k].split(","))
            end = int(fields["end"])
            if end in details or entry["dynamic"] > entry["restarts"] or entry["restarts"] > entry["breaks"]:
                raise ValueError("duplicate or inconsistent submission")
            details[end] = entry
        elif "HarbourGuest:" in line:
            m = re.search(r"end=(\d+) frames=(\d+)\s*$", line)
            if not m:
                raise ValueError("incomplete guest record")
            guest.append(tuple(map(int, m.groups())))
    return details, guest


def window(text, gaps):
    start, stop = gaps[0][0], gaps[-1][1]
    details, guest = read_detail(text)
    samples = [(t, n) for t, n in guest if start <= t <= stop]
    if len(samples) < 2 or any(a >= b or x > y for (a, x), (b, y) in zip(samples, samples[1:])):
        raise ValueError("missing or nonmonotone guest counter")
    rows = [r for r in parse(text) if start <= r["end"] - r["dt"]*1000 and r["end"] <= stop]
    if len(rows) < 2 or not all("seq" in r for r in rows) or any(b["seq"] != a["seq"] + 1 for a, b in zip(rows, rows[1:])):
        raise ValueError("insufficient or missing swaps")
    joined = []
    for r in rows:
        d = details.get(r["end"])
        if d is None or not r.get("phases") or d["breaks"] > r["uploads"]:
            raise ValueError("incomplete or inconsistent swap coverage")
        joined.append((r, d))
    if len({d["mode"] for _, d in joined}) != 1:
        raise ValueError("mixed modes in capture")
    return joined, samples


def report(text, gaps):
    rows, samples = window(text, gaps)
    (t0, n0), (t1, n1) = samples[0], samples[-1]
    progress = (n1-n0)*1e9/(t1-t0)
    print(f"{len(rows)} matched swaps | guest {progress:.2f} FPS, {n1-n0} over {(t1-t0)/1e9:.2f}s"
          f" | {len(samples)} presenter reads")
    print("Medians in ms | wall / thread CPU")
    for step in STEPS:
        print(f"{step:10} {median(d[step] for _, d in rows)/1000:7.3f} "
              f"{median(d[step+'_cpu'] for _, d in rows)/1000:7.3f}")
    print("Mean counts", " ".join(f"{k}={mean(d[k] for _, d in rows):.1f}" for k in COUNTS))
    residual = [r['submit']-sum(d[k] for k in STEPS) for r, d in rows]
    print(f"Median residual {median(residual)/1000:.3f} ms")
    modes = sorted({d["mode"] for _, d in rows})
    print("Modes", modes)
    print("Four consecutive mean swap intervals (ms)", " ".join(
        f"{mean(r['dt'] for r, _ in rows[i*len(rows)//4:(i+1)*len(rows)//4])/1000:.2f}"
        for i in range(4)) if len(rows) >= 4 else "N/A")
    steady = sorted(((r, d) for r, d in rows if r["submits"] == 4), key=lambda x:x[0]["uploads"])
    n = len(steady)//4
    if n:
        for group in (steady[:n], steady[-n:]):
            print(f"{n} swaps", " ".join(f"{k}={median(r[k] for r,_ in group):.1f}"
                                           for k in ("draws", "uploads")),
                  " ".join(f"{k}={median(d[k] for _,d in group):.1f}"
                           for k in ("breaks", "restarts", "execute", "reset", "endbuf")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    try:
        report((folder/"cost.log").read_text(), latency_rows((folder/"latency.txt").read_text())[0])
    except (OSError, ValueError) as error:
        parser.error(str(error))
