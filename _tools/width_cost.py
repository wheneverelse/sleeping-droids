"""Summarize complete first-request intervals in a single BLAST window."""
import argparse
from pathlib import Path
import re
from statistics import mean

from harbour_frames import latency_rows


def summarize(text, start, stop):
    rows = []
    previous = None
    for line in text.splitlines():
        if "HarbourWidth" not in line:
            continue
        match = re.search(r"end=(\d+) width=(\d+) faults=(\d+) touched=(\d+) "
                          r"cleared=(\d+) staged=(\d+)\s*$", line)
        if not match:
            raise ValueError("invalid width probe")
        end, width, faults, touched, cleared, staged = map(int, match.groups())
        if previous is not None:
            if previous >= end:
                raise ValueError("out-of-order records")
            if start <= previous and end <= stop:
                if width not in (1, 16, 64) or faults > touched or not touched <= cleared:
                    raise ValueError("invalid page counts")
                rows.append((width, faults, touched, cleared, staged))
        previous = end
    if not rows or len({r[0] for r in rows}) != 1:
        raise ValueError("no complete intervals or mixed modes")
    fields = ("callbacks", "touched", "cleared", "staged")
    return f"{len(rows)} intervals width={rows[0][0]} " + " ".join(
        f"{name}={mean(col):.2f}" for name, col in zip(fields, list(zip(*rows))[1:]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("latency", type=Path)
    args = parser.parse_args()
    gaps = latency_rows(args.latency.read_text())[0]
    print(summarize(args.log.read_text(), gaps[0][0], gaps[-1][1]))
