"""I-040 issue-to-issue wall and thread CPU timing for the RGBA8 matrix."""
import argparse
from pathlib import Path
from statistics import median

from fused_matrix import windows
from gpu_matrix import ordinary, verified_frames
from harbour_frames import latency_rows

JITTER_NS = 100_000
FIELDS = ("issue", "issueCpu", "replayNs", "replayCpu", "submitNs", "submitCpu", "ns")


def residual(ns):
    # Wall and CPU clocks are sampled separately. Only derived differences
    # can use this tolerance, never raw counters or backwards timestamps.
    if ns <= -JITTER_NS:
        raise ValueError("inconsistent wall and CPU timing or overlapping phases")
    return max(0, ns)


def validate(frames):
    previous = None
    for frame in frames:
        for row in frame:
            for field in FIELDS:
                if row.get(field, -1) < 0:
                    raise ValueError(f"missing or negative {field}")
            if previous is not None and (row["issue"] <= previous["issue"] or
                                         row["issueCpu"] < previous["issueCpu"]):
                raise ValueError("nonmonotone issue timestamps")
            for phase in ("replay", "submit"):
                residual(row[phase + "Ns"] - row[phase + "Cpu"])
            previous = row


def slot(previous, current):
    # Submission is timed after issue, so it belongs to the next interval.
    wall = current["issue"] - previous["issue"]
    cpu = current["issueCpu"] - previous["issueCpu"]
    replay, replay_cpu = current["replayNs"], current["replayCpu"]
    submit, submit_cpu = previous["submitNs"], previous["submitCpu"]
    remainder = residual(wall - replay - submit)
    remainder_cpu = residual(cpu - replay_cpu - submit_cpu)
    return dict(interval=wall, threadCpu=cpu, wallResidual=residual(wall - cpu),
                replay=replay, replayCpu=replay_cpu, priorSubmit=submit,
                priorSubmitCpu=submit_cpu, remainder=remainder,
                remainderCpu=remainder_cpu, replayResidual=residual(replay - replay_cpu),
                priorSubmitResidual=residual(submit - submit_cpu),
                remainderResidual=residual(remainder - remainder_cpu), gpu=current["ns"])


def samples(kept):
    # Retain sampled and irregular frames as possible predecessors. Never
    # chain consecutive entries of the filtered ordinary-frame list.
    closes = {f[-1]["serial"]: f[-1] for f in kept if f[-1]["close"]}
    for frame in ordinary(kept):
        first = frame[0]
        prev = closes.get(first["serial"] - 1)
        if prev is None or prev["frame"] + 1 != first["frame"]:
            continue
        slots = [slot(a, b) for a, b in zip([prev, *frame[:-1]], frame)]
        totals = {key: sum(s[key] for s in slots) for key in slots[0]}
        yield (*slots, totals)


def summarize(rows):
    return [{key: median(r[key] for r in column) for key in column[0]}
            for column in zip(*rows)]


def analyze(frames):
    validate(frames)
    grouped = {0: [], 1: []}
    for mode, _, _, kept in windows(frames, True):
        rows = list(samples(kept))
        if not rows:
            raise ValueError("no consecutive ordinary frame intervals")
        grouped[mode].extend(rows)

    lines = ["Medians in ms. Residuals are wall time minus thread CPU. "
             "Remainder excludes replay and prior submit. GPU is summed query time."]
    results = {}
    for mode, rows in grouped.items():
        results[mode] = summarize(rows)
        lines.append(f"rgbaMode={mode} ({'on' if mode else 'off'}) | {len(rows)} frames")
        for label, values in zip(("slot 1", "slot 2", "slot 3", "frame"), results[mode]):
            lines.append(label + " | " + " ".join(f"{k}={v/1e6:.3f}" for k, v in values.items()))
    off, on = results[0][-1], results[1][-1]
    lines.append("frame median on minus off (ms) | " +
                 " ".join(f"{k}={(on[k]-off[k])/1e6:+.3f}" for k in off))
    return "\n".join(lines)


def report(folder, missing=None):
    gaps = latency_rows((folder / "latency.txt").read_text())[0]
    if not gaps:
        raise ValueError("no display intervals")
    log = (folder / "cost.log").read_text()
    return analyze(verified_frames(log, gaps[0][0], gaps[-1][1], missing))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--missing-serial", type=int, help="one confirmed missing GPU record")
    args = parser.parse_args()
    print(report(args.folder, args.missing_serial))
