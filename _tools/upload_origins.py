"""Reconcile I-026 upload sources with complete HarbourGPU frames."""
import argparse
from pathlib import Path

from gpu_spans import select
from harbour_frames import latency_rows

SOURCES = ("other", "vertex", "index", "texture", "memexport", "resolve")


def reconcile(text, frames):
    expected = {r["serial"]: r for frame in frames for r in frame}
    found = {}
    for line in text.splitlines():
        if "origins=" not in line:
            continue
        key, *fields = line.split("origins=", 1)[1].split()
        serial = int(key)
        if serial not in expected:
            continue
        if serial in found or len(fields) != len(SOURCES):
            raise ValueError(f"duplicate or partial origin row {serial}")
        rows = [tuple(map(int, field.split(","))) for field in fields]
        for row in rows:
            calls, ranges, uploads, breaks, repeat, again, size = row
            if (min(row) < 0 or breaks > uploads or repeat > uploads or
                    again > min(repeat, breaks) or breaks - again > uploads - repeat):
                raise ValueError(f"inconsistent source counts {serial}")
        for i, name in ((2, "uploads"), (3, "breaks"), (6, "bytes")):
            if sum(row[i] for row in rows) != expected[serial].get(name):
                raise ValueError(f"{name} mismatch at {serial}")
        found[serial] = rows
    if not expected or found.keys() != expected.keys():
        raise ValueError("missing origin data")
    return found


def report(frames, found):
    print(f"{len(frames)} complete frames, per-frame averages")
    print("Source       Requests    Ranges   Uploads    Breaks   Repeats  Re-breaks       KiB")
    for i, name in enumerate(SOURCES):
        rows = [found[r["serial"]][i] for frame in frames for r in frame]
        means = [sum(col) / len(frames) for col in zip(*rows)]
        means[-1] /= 1024
        print(f"{name:11}" + "".join(f"{n:10.2f}" for n in means))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    gaps = latency_rows((folder / "latency.txt").read_text())[0]
    text = (folder / "cost.log").read_text(errors="replace")
    frames = select(text, gaps[0][0], gaps[-1][1])
    found = reconcile(text, frames)
    print(f"Verified {len(found)} submissions")
    report(frames, found)
    for i in range(3):
        slots = [[f[i]] for f in frames if len(f) == 3]
        if slots:
            print(f"Slot {i + 1}")
            report(slots, found)


if __name__ == "__main__":
    main()
