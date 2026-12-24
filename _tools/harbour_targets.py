"""Check saved Harbour gameplay against 30 and 60 FPS targets. No device access."""
import argparse
import json
import math
from pathlib import Path
from statistics import median

from harbour_frames import MS, average, fmt, latency_rows, report_summary


def guest_summary(report, seconds):
    # Reuse the export validator. The original 54 FPS screen is specific to 60.
    report_summary([report], 120)
    target = report["limit"]
    if target not in (30, 60):
        raise ValueError("requires a 30 or 60 FPS report")
    elapsed = 0
    rows = []
    for sample in reversed(report["samples"]):
        rows.append(sample)
        elapsed += sample["ms"]
        if elapsed >= seconds * 1000:
            break
    rate, known = average(rows)
    low = sum(row["ms"] for row in rows if row["fps"] is not None and row["fps"] < .9 * target)
    coarse = any(row["ms"] > 2000 for row in rows)
    complete = elapsed >= seconds * 1000 and not coarse
    status = "incomplete" if not complete or known < elapsed else (
        "within screen" if abs(rate - target) <= 1 and not low else "outside screen")
    lines = [f"{report['scene']} | {target} FPS configured | last {elapsed / 1000:.3f} s",
             f"Guest {fmt(rate)} fps | {known}/{elapsed} ms known | {low} ms below "
             f"{.9 * target:g} fps | {status}"]
    if coarse:
        lines.append("Sampling gap over 2 s")
    for key in ("cpu", "gpu"):
        values = [row[key] for row in rows if row[key] is not None]
        peak = max(values, default=None)
        high = sum(v >= 30 for v in values)
        line = (f"{key.upper()} median {fmt(median(values) if values else None)}% "
                f"peak {fmt(peak)}% | known {len(values)}/{len(rows)}")
        if target == 30:
            usage = "exceeded" if high else (
                "all samples below 30%" if complete and len(values) == len(rows) else "incomplete")
            line += f" | {high} samples >=30% | {usage}"
        lines.append(line)
    if target == 30:
        lines.append("Fan and thermal stability unknown from schema 1")
    return lines


def merge_snapshots(snapshots):
    """Accept chronological rolling snapshots sharing at least one timestamp."""
    times = []
    period = None
    for raw in snapshots:
        gaps, _ = latency_rows(raw)
        current = int(raw.strip().splitlines()[0])
        if period is not None and current != period:
            raise ValueError("refresh changed")
        period = current
        new = [gaps[0][0]] + [b for _, b, _ in gaps]
        if not times:
            times = new
            continue
        if times[-1] not in new:
            raise ValueError("snapshots out of order or no overlap")
        count = new.index(times[-1]) + 1
        if times[-count:] != new[:count]:
            raise ValueError("inconsistent snapshot overlap")
        times.extend(new[count:])
    if not times:
        raise ValueError("empty snapshot sequence")
    return times


def display_summary(snapshots, target, seconds):
    times = merge_snapshots(snapshots)
    # Keep whole intervals only, working back from the last actual present.
    gaps = []
    elapsed = 0
    for i in range(len(times) - 1, 0, -1):
        gap = times[i] - times[i - 1]
        gaps.append(gap)
        elapsed += gap
        if elapsed >= seconds * 10**9:
            break
    gaps.sort()
    duration = elapsed / 1e9
    fps = len(gaps) / duration
    p50, p95, p99 = (gaps[math.ceil(p * len(gaps) / 100) - 1] / MS for p in (50, 95, 99))
    worst = gaps[-1] / MS
    long = sum(g * target > 1500 * MS for g in gaps)
    very_long = sum(g >= 50 * MS for g in gaps)
    steady = (abs(fps - target) <= 1 and abs(p50 - 1000 / target) <= 2
              and p95 < 1200 / target and p99 < 1200 / target and worst <= 2004 / target)
    status = "incomplete" if duration < seconds else ("within screen" if steady else "outside screen")
    return [f"Display {fps:.2f} fps over {duration:.3f} s | {len(gaps)} intervals | {status}",
            f"p50 {p50:.3f} p95 {p95:.3f} p99 {p99:.3f} worst {worst:.3f} ms",
            f">1.5 periods {long} | >=50 ms {very_long} ({60 * very_long / duration:.2f}/min)"]


def analyze(reports, seconds=30, index=None, snapshots=None):
    if not isinstance(reports, list) or not reports or not 30 <= seconds <= 120:
        raise ValueError("invalid export or duration")
    if index is not None and not 1 <= index <= len(reports):
        raise ValueError("invalid report index")
    if snapshots is not None and index is None:
        raise ValueError("pair snapshots with one explicit report")
    lines = []
    seen = set()
    for number, report in enumerate(reports, 1):
        if index is not None and index != number:
            continue
        fingerprint = json.dumps(report, sort_keys=True)
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        if index is None and isinstance(report, dict) and report.get("limit") not in (30, 60):
            continue
        lines.append(f"Export #{number}")
        lines.extend(guest_summary(report, seconds))
        if snapshots is not None:
            lines.extend(display_summary(snapshots, report["limit"], seconds))
        else:
            lines.append("Presentation intervals unavailable")
    if not lines:
        raise ValueError("no 30 or 60 FPS reports")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("--seconds", type=int, default=30, help="minimum window, 30 to 120")
    parser.add_argument("--report", type=int, help="one-based export index")
    parser.add_argument("--latency", nargs="+", type=Path, help="matching snapshots in time order")
    args = parser.parse_args()
    try:
        snapshots = (p.read_text() for p in args.latency) if args.latency else None
        print(analyze(json.loads(args.export.read_text()), args.seconds, args.report, snapshots))
    except (OSError, TypeError, KeyError, AttributeError, OverflowError, json.JSONDecodeError):
        parser.error("check saved files and schema 1 fields")
    except ValueError as error:
        # File contents can appear in integer conversion errors.
        parser.error("check numeric inputs" if "invalid literal" in str(error) else str(error))


if __name__ == "__main__":
    main()
