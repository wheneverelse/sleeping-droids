"""Read cumulative retired GPU timestamps from a slicepass30 capture."""
import argparse
from pathlib import Path
import re
from statistics import median

from gpu_spans import select
from harbour_frames import latency_rows


KINDS = ("resolve copy", "clear", "host depth", "EDRAM dump",
         "texture load", "float conversion", "other")
EXTENDED = 6 + 2 * len(KINDS)


def segments(data, duration):
    last = None
    spans = []
    for token in data.split():
        row = tuple(map(int, token.split(",")))
        if last is None:
            last = (0,) * len(row)
        if len(row) == EXTENDED and sum(row[6::2]) != row[4]:
            raise ValueError("dispatch totals disagree")
        if len(row) not in (6, EXTENDED) or len(row) != len(last) or any(a < b for a,b in zip(row,last)):
            raise ValueError("invalid or decreasing slice counters")
        spans.append(tuple(a-b for a,b in zip(row,last)))
        last = row
    if len(spans) != 9 or last[0] != duration:
        raise ValueError("incomplete timestamp coverage")
    return spans


def summarize(frames, log):
    tagged = {}
    for line in log.splitlines():
        match = re.search(r"\bslices=(\d+) (.+)", line)
        if match:
            serial = int(match[1])
            if serial in tagged:
                raise ValueError("duplicate slice row")
            tagged[serial] = match[2]
    control, sampled, windows = [], [], []
    for frame in frames:
        if len(frame) != 3 or frame[2]["draws"] < 2000:
            continue
        row = frame[2]
        if row["frame"] % 5:
            control.append(row["ns"])
        else:
            if row["serial"] not in tagged:
                raise ValueError("missing slices for sampled submission")
            windows.append(segments(tagged[row["serial"]], row["ns"]))
            sampled.append(row["ns"])
    if not sampled or not control:
        raise ValueError("need both sampled and ordinary third submissions")
    lines = [f"Slot 3 | sampled {len(sampled)} median {median(sampled)/1e6:.3f} ms"
             f" | ordinary {len(control)} median {median(control)/1e6:.3f} ms",
             "Segment   GPU ms   Draws   Passes   Elements   Dispatches   Copies (medians)"]
    for i, group in enumerate(zip(*windows),1):
        ns, draws, passes, elements, dispatches, copies = map(median, zip(*(r[:6] for r in group)))
        lines.append(f"{i:7} {ns/1e6:8.3f} {draws:7g} {passes:8g} {elements:10.0f} {dispatches:12g} {copies:8g}")
    def share(group, field):
        total = sum(row[field] for row in group)
        return 100*sum(row[field] for row in group[6:])/total if total else None
    for name, field in (("GPU time",0), ("draws",1), ("dispatches",4), ("copies",5)):
        values = [share(group,field) for group in windows]
        valid = [v for v in values if v is not None]
        if valid:
            lines.append(f"Last three segments | median share of {name} {median(valid):.2f}%"
                         f" ({len(valid)} samples)")
    # Compare like segments. Avoid splitting equal dispatch counts into quartiles.
    for i in (6, 7, 8):
        batch = [w[i] for w in windows]
        counts = sorted({r[4] for r in batch})
        if len(counts) <= 8:
            for count in counts:
                subset = [r for r in batch if r[4] == count]
                elapsed = median(r[0] for r in subset) / 1e6
                passes = median(r[2] for r in subset)
                lines.append(f"Segment {i+1} | {count} dispatches | n={len(subset)}"
                             f" | median {elapsed:.3f} ms | {passes:g} passes")
    if any(len(w[0]) != len(windows[0][0]) for w in windows):
        raise ValueError("mixed slice formats")
    if len(windows[0][0]) == EXTENDED:
        lines.append("Dispatch kind | total calls | total groups | median groups by segment (1 to 9)")
        for k, name in enumerate(KINDS):
            field = 6 + 2*k
            calls = sum(r[field] for w in windows for r in w)
            groups = sum(r[field+1] for w in windows for r in w)
            medians = [median(r[field+1] for r in batch) for batch in zip(*windows)]
            lines.append(f"{name} | {calls} | {groups} | " + " ".join(f"{n:g}" for n in medians))
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    try:
        log = (folder/"cost.log").read_text()
        gaps, _ = latency_rows((folder/"latency.txt").read_text())
        print(summarize(select(log,gaps[0][0],gaps[-1][1]),log))
    except (OSError,ValueError) as error:
        parser.error(str(error))
