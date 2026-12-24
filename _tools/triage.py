"""Summarize local report exports. Never copy raw log text into Markdown."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import statistics

SCENES = ("Startup", "Main menu", "Follow Naz", "Free roam", "Cutscene", "Other")
ISSUES = ("Slow frames", "Lighting", "Textures", "Input", "Other")
ROOT = Path(__file__).resolve().parents[1]


def summarize(paths):
    groups = defaultdict(list)
    logs = Counter()
    seen = set()
    for path in paths:
        if path.suffix.lower() in (".txt", ".log"):
            with path.open(errors="replace") as stream:
                for line in stream:
                    for kind in ("fatal", "error", "timeout", "texture", "shader", "pipeline", "device_lost"):
                        if kind in line.lower():
                            logs[kind] += 1
            continue
        reports = json.loads(path.read_text())
        if not isinstance(reports, list):
            raise ValueError("Expected a Harbour report export")
        for report in reports:
            if report["schema"] != 1 or report["scene"] not in SCENES or report["symptom"] not in ISSUES:
                raise ValueError("Unknown report schema or classification")
            identity = json.dumps(report, sort_keys=True)
            if identity in seen:
                continue
            seen.add(identity)
            samples = report["samples"]
            if not 1 <= len(samples) <= 120:
                raise ValueError("Invalid buffer size")
            for sample in samples:
                for metric in ("fps", "cpu", "gpu"):
                    v = sample[metric]
                    if v is not None and (type(v) not in (float, int) or not 0 <= v <= (1000 if metric == "fps" else 100)):
                        raise ValueError("Invalid metric")
            model = re.sub(r"[^a-zA-Z0-9 .-]", "", report["model"])[:50]
            groups[report["scene"], report["symptom"], model].append(samples)
    lines = ["# Investigation candidates", "", "Sorted by unique report count. Medians cover the last ten samples per report. N/A means unavailable.", ""]
    for (scene, issue, model), buffers in sorted(groups.items(), key=lambda item: -len(item[1])):
        lines.append(f"## {scene} / {issue} / {model} ({len(buffers)})")
        for metric in ("fps", "cpu", "gpu"):
            values = [s[metric] for buf in buffers for s in buf[-10:] if s[metric] is not None]
            result = f"{statistics.median(values):.1f}" if values else "N/A"
            lines.append(f"- {metric.upper()} median {result}")
        matches = []
        for path in sorted((ROOT / "04-issues").glob("SD-*.md")):
            text = path.read_text()
            if f"scene: {scene}\n" in text and f"symptom: {issue}\n" in text:
                matches.append(path.stem)
        lines.append("Compare with " + ", ".join(matches) if matches else "Reproduce before filing a new issue.")
        lines.append("")
    if logs:
        lines.extend(["## Raw log keyword counts across files", ""])
        lines.extend(f"- {key} {value}" for key, value in logs.most_common())
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    try:
        print(summarize(args.files))
    except (ValueError, TypeError, KeyError, OSError) as exc:
        parser.error(str(exc))
