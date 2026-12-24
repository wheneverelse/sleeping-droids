"""Offline Harbour diagnostics. Read one saved artifact, print aggregates only."""
import argparse
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
import re
from statistics import median

from triage import ISSUES, SCENES

MS = 1_000_000
PENDING = 2**63 - 1
LONG = 25 * MS  # 1.5 target periods, not an exact count of missed vsyncs.
THREADS = ("GPU Commands", "Main XThread", "SDLThread", "SDLActivity",
           "AK::IOThread", "rex-profiler", "Vulkan Pipeline", "Audio Worker",
           "AK::EventManage", "XThread", "VsyncReceiver")


def thread_role(name):
    return next((role for role in THREADS if name.startswith(role)), "other")


def number(value, high):
    if type(value) not in (int, float) or not 0 <= value <= high:
        raise ValueError("metric out of range")
    return value


def average(samples, key="fps"):
    known = [s for s in samples if s[key] is not None]
    ms = sum(s["ms"] for s in known)
    rate = sum(s[key] * s["ms"] for s in known) / ms if ms else None
    return rate, ms


def fmt(value):
    return "N/A" if value is None else f"{value:.2f}"


def report_summary(data, tail):
    if not isinstance(data, list) or not data or not 1 <= tail <= 120:
        raise ValueError("expected a nonempty export and tail of 1 to 120")
    lines = ["Presenter-sampled guest output. Positions count back from the last sample end."]
    seen = set()
    for index, report in enumerate(data, 1):
        if (not isinstance(report, dict) or type(report["schema"]) is not int
                or report["schema"] != 1 or report["scene"] not in SCENES
                or report["symptom"] not in ISSUES or report["disc"] != "76B40B17"):
            raise ValueError("unrecognised Harbour report")
        identity = json.dumps(report, sort_keys=True)
        if identity in seen:
            continue
        seen.add(identity)
        samples = report["samples"]
        if not isinstance(samples, list) or not 1 <= len(samples) <= 120:
            raise ValueError("invalid sample buffer")
        for sample in samples:
            if type(sample["ms"]) is not int or not 0 < sample["ms"] < PENDING:
                raise ValueError("invalid duration")
            for metric in ("fps", "cpu", "gpu"):
                if sample[metric] is not None:
                    number(sample[metric], 1000 if metric == "fps" else 100)
            for metric, ceiling in (("presentFps", 1000), ("handoffMs", 10000)):
                if sample.get(metric) is not None:
                    number(sample[metric], ceiling)
        limit = number(report["limit"], 1000) if report["limit"] is not None else "N/A"
        rows = samples[-tail:]
        total = sum(s["ms"] for s in rows)
        rate, known = average(rows)
        lines.append(f"Export #{index} {report['scene']} / {report['symptom']} "
                     f"limit {limit} | last {len(rows)}/{len(samples)} samples")
        lines.append(f"  Weighted guest fps {fmt(rate)} | known {known}/{total} ms")
        if any("presentFps" in row for row in rows):
            presented, measured = average([r for r in rows if "presentFps" in r], "presentFps")
            lines.append(f"  Weighted queue presents/s {fmt(presented)} | known {measured}/{total} ms")
        if any("handoffMs" in row for row in rows):
            delays = [r["handoffMs"] for r in rows if r.get("handoffMs") is not None]
            lines.append(f"  Median of handoff means {fmt(median(delays) if delays else None)} ms"
                         f" | known {len(delays)}/{len(rows)} samples")
        longest = run = 0
        cursor = -total
        worst = None
        for row in rows:
            fps = row["fps"]
            run = run + row["ms"] if fps == 0 else 0
            longest = max(longest, run)
            if fps is not None and (worst is None or fps < worst[0]):
                worst = (fps, cursor, cursor + row["ms"])
            cursor += row["ms"]
        if worst:
            lines.append(f"  Lowest {fmt(worst[0])} fps at [{worst[1]}, {worst[2]}) ms"
                         f" | longest observed zero run {longest} ms")
        for label, group in (("<54", [s for s in rows if s["fps"] is not None and s["fps"] < 54]),
                             (">=54", [s for s in rows if s["fps"] is not None and s["fps"] >= 54])):
            if not group:
                continue
            metrics = []
            for key in ("gpu", "cpu"):
                values = [s[key] for s in group if s[key] is not None]
                metrics.append(f"{key} {fmt(median(values) if values else None)} ({len(values)}/{len(group)})")
            lines.append(f"  {label} fps for {sum(s['ms'] for s in group)} ms | "
                         "sample medians % " + " | ".join(metrics))
    return "\n".join(lines)


def profile_summary(data):
    window = re.search(r"^harbour profile \(last (\d+) s window", data, re.M)
    counts = re.search(r"^samples: (\d+) in window, dropped (\d+)", data, re.M)
    if not window or not counts:
        raise ValueError("expected Harbour profile")
    threads, modules, functions = [], {}, Counter()
    section = None
    for line in data.splitlines():
        if line.startswith(("threads (", "by module:", "top functions (")):
            section = line.split()[0]
            continue
        match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)%\s+(.+)", line)
        if not match:
            continue
        pct, name = number(float(match[1]), 100), match[2].strip()
        if section == "threads":
            threads.append((pct, thread_role(name)))
        elif section == "by":
            modules[name] = pct
        elif section == "top":
            functions[name.removeprefix("__imp__")] += pct
    if not threads or not modules or not functions or int(window[1]) == 0:
        raise ValueError("incomplete profile")
    lines = [f"Profile ~{window[1]} s | {counts[1]} samples | dropped counter {counts[2]}",
             "Thread CPU (% of one core each, duplicate names retained)"]
    for pct, role in sorted(threads, reverse=True):
        if pct >= 5 or role in ("GPU Commands", "Main XThread", "rex-profiler", "SDLThread"):
            lines.append(f"  {role} {pct:.1f}%")
    lines.append("Module PC samples (%)")
    for name in ("libc.so", "librexruntime.so", "libllvm-qgl.so", "libmain.so",
                 "vulkan.adreno.so", "librexgpu-xenos.so"):
        if name in modules:
            lines.append(f"  {name} {modules[name]:.1f}%")
    lines.append("Selected top function PC samples (%), independent of thread CPU")
    for name in ("nanosleep", "read", "sched_yield", "pthread_mutex_trylock",
                 "sub_82BB83F0", "sub_82BBC580"):
        if name in functions:
            lines.append(f"  {name} {functions[name]:.1f}%")
    return "\n".join(lines)


def latency_rows(data):
    lines = data.strip().splitlines()
    if not lines or not lines[0].strip().isdigit() or int(lines[0]) <= 0:
        raise ValueError("expected a single SurfaceFlinger latency snapshot")
    frames = {}
    ignored = 0
    for line in lines[1:]:
        if not line.strip():
            continue
        _, present, ready = map(int, line.split())
        if not 0 < present < PENDING:
            ignored += 1
            continue
        if frames and present < next(reversed(frames)):
            raise ValueError("unordered presents or multiple snapshots")
        ready = ready if 0 < ready <= present else None
        if present in frames:
            ignored += 1
            if ready != frames[present]:
                frames[present] = None
        else:
            frames[present] = ready
    if len(frames) < 2:
        raise ValueError("need at least two distinct presents")
    times = list(frames)
    return [(a, b, frames[b]) for a, b in zip(times, times[1:])], ignored


def state_summary(stream, offset, start, end):
    """Intersect half-open thread states with one display interval in trace time."""
    start, end = start + offset, end + offset
    totals, last_end = defaultdict(Counter), {}
    roles, processes = {}, set()
    for row in csv.DictReader(stream):
        ts, dur = int(row["ts"]), int(row["dur"])
        if dur <= 0:
            raise ValueError("expected closed thread states")
        left, right = max(start, ts), min(end, ts + dur)
        if left >= right:
            continue
        processes.add(int(row["upid"]))
        key = int(row["utid"])
        if left < last_end.get(key, start):
            raise ValueError("overlapping or unordered states")
        last_end[key] = right
        roles[key] = thread_role(row["thread"])
        state = row["state"]
        group = {"Running": "cpu", "R": "runnable", "R+": "runnable",
                 "S": "sleep", "D": "disk_sleep"}.get(state, "other")
        totals[key][group] += right - left
    if len(processes) != 1:
        raise ValueError("need one overlapping game process, check clock offset and trace")
    lines = ["Worst gap thread overlap in ms (D = uninterruptible sleep)",
             "  role / utid | running | runnable | S | D | other | uncovered"]
    ranked = sorted(totals, key=lambda k: totals[k]["cpu"] + totals[k]["runnable"], reverse=True)
    for i, key in enumerate(ranked):
        if i >= 8 and roles[key] not in ("Main XThread", "GPU Commands", "SDLThread"):
            continue
        counts = totals[key]
        values = [counts[k] for k in ("cpu", "runnable", "sleep", "disk_sleep", "other")]
        values.append(end - start - sum(values))
        lines.append(f"  {roles[key]} / {key} | " + " | ".join(f"{n / MS:.3f}" for n in values))
    return lines


def present_summary(data, states=None, offset=None):
    if (states is None) != (offset is None):
        raise ValueError("supply both states and verified trace minus present clock offset in ns")
    gaps, ignored = latency_rows(data)
    times = sorted(b - a for a, b, _ in gaps)
    n = len(times)
    elapsed = sum(times)
    lines = [f"{n} intervals over {elapsed / 1e9:.3f} s | {n * 1e9 / elapsed:.2f} presented fps"
             f" | {ignored} ignored rows",
             " | ".join(f"p{p} {times[math.ceil(p*n/100)-1]/MS:.3f} ms" for p in (50, 95, 99)),
             f">25 ms {sum(t > LONG for t in times)}/{n} | >50 ms {sum(t > 50*MS for t in times)}/{n}"]
    for label, long_gap in (("Regular", False), ("Long", True)):
        group = [(a, b, ready) for a, b, ready in gaps if (b - a > LONG) == long_gap]
        if not group:
            continue
        before = [max(0, ready - a) for a, _, ready in group if ready is not None]
        mid = fmt(median(before) / MS if before else None)
        lines.append(f"{label} | ready known {len(before)}/{len(group)} | "
                     f"already ready {before.count(0)} | median before ready {mid} ms")
    ranked = sorted(enumerate(gaps, 1), key=lambda item: item[1][1] - item[1][0], reverse=True)
    for i, (a, b, ready) in ranked[:3]:
        split = "N/A"
        if ready is not None:
            cut = max(a, ready)
            split = f"{(cut-a)/MS:.3f} / {(b-cut)/MS:.3f} ms"
        lines.append(f"  Gap #{i} {(b-a)/MS:.3f} ms | before / after ready {split}")
    if states is not None:
        start, end, _ = ranked[0][1]
        lines.extend(state_summary(states, offset, start, end))
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    for mode in ("reports", "profile", "presents"):
        command = commands.add_parser(mode)
        command.add_argument("file", type=Path)
        if mode == "reports":
            command.add_argument("--tail", type=int, default=10, help="number of latest samples")
        if mode == "presents":
            command.add_argument("--states", type=Path, help="harbour_states.sql result CSV")
            command.add_argument("--offset-ns", type=int, help="trace clock minus display clock")
    args = parser.parse_args()
    try:
        data = args.file.read_text()
        if args.mode == "reports":
            result = report_summary(json.loads(data), args.tail)
        elif args.mode == "profile":
            result = profile_summary(data)
        elif args.states:
            with args.states.open(newline="") as stream:
                result = present_summary(data, stream, args.offset_ns)
        else:
            result = present_summary(data, offset=args.offset_ns)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, csv.Error, OverflowError):
        parser.error("invalid or incomplete input, check format, sample range and clock alignment")
    print(result)


if __name__ == "__main__":
    main()
