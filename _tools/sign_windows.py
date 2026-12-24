"""Summarize complete 32-draw texture sign windows from Android logcat -v epoch."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse


def summarize(lines, start=0, end=float("inf")):
    groups = defaultdict(list)
    for line in lines:
        if "HarbourSigns:" not in line:
            continue
        stamp = float(line.split()[0])
        if not start <= stamp < end:
            continue
        h, serial, changes, size, count, mod, mask, signs = line.split("HarbourSigns:")[1].split()
        groups[h, int(serial)].append((int(changes), int(size), int(count), (mod, mask, signs)))
    hist = defaultdict(Counter)
    changes = Counter()
    for (h, serial), rows in groups.items():
        n, size = rows[0][:2]
        if (len(rows) != size or sum(r[2] for r in rows) != 32 or
                len({r[3] for r in rows}) != size or any(r[:2] != (n, size) for r in rows)):
            raise ValueError(f"incomplete window {h} {serial}")
        changes[h] += n
        for _, _, count, key in rows:
            hist[h][key] += count
    return hist, changes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--start", type=float, default=0)
    parser.add_argument("--end", type=float, default=float("inf"))
    args = parser.parse_args()
    hist, changes = summarize(args.log.read_text().splitlines(), args.start, args.end)
    for h, counts in sorted(hist.items()):
        print(h[:4], sum(counts.values()), "draws", changes[h], "changes", len(counts), "keys")
        for (mod, mask, signs), n in counts.most_common(3):
            print(" ", n, mod, mask, signs if int(signs, 16) else "zero")
