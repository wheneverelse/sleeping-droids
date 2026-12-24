"""Estimate GPU pass costs from rotating one-in-eight pass samples."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re
from statistics import median

from gpu_slices import segments
from harbour_frames import latency_rows


def rank_nine(groups, phases):
    # Include rotations without a hit in the denominator. Each offset
    # estimates a different subset of passes in the same frame.
    ranked = []
    for name, hits in groups.items():
        cost = sum(ns / phases[p] for p,ns,*_ in hits)
        frequency = sum(1 / phases[p] for p,*_ in hits)
        _,ns,draws,area = map(median,zip(*hits))
        ranked.append((cost, f"{name} {len(hits):5} {frequency:6.2f} {cost/1e6:7.3f}"
                       f" {ns/1e3:8.2f} {draws:5g} {area:9.0f}"))
    return ["Segment 9 by rotation | group | samples | passes/frame | ms/frame | median us | draws | scissor px",
            *(line for _,line in sorted(ranked,reverse=True))]


def analyze(frames, log, prefix=None, rank=False):
    if rank and prefix is not None:
        raise ValueError("ranking requires full pass coverage")
    ninth = defaultdict(list)
    late = "latepass=" in log
    if late and ("passmap=" in log or prefix is not None):
        raise ValueError("latepass requires a complete unmixed capture")
    sections = (7, 8, 9) if late else (8, 9)
    tagged = {}
    for kind, serial, data in re.findall(r"\b(passmap|latepass|slices)=(\d+) (.+)", log):
        key = kind, int(serial)
        if key in tagged:
            raise ValueError("duplicate telemetry")
        tagged[key] = data
    bins = defaultdict(list)
    totals = Counter()
    by_draws = Counter()
    phases = Counter()
    sampled, ordinary = [], []
    for frame in frames:
        if len(frame) != 3 or frame[2]["draws"] < 2000:
            continue
        row = frame[2]
        if row["frame"] % 5:
            ordinary.append(row["ns"])
            continue
        serial = row["serial"]
        spans = segments(tagged.get(("slices", serial), ""), row["ns"])
        phase = row["frame"] // 5 % 8
        labels = [seg for seg in sections for _ in range(spans[seg-1][2])]
        expected = list(range(phase, len(labels), 8))
        records = tagged.get(("latepass" if late else "passmap", serial), "").split()
        if prefix is not None:
            if prefix < spans[7][2] or prefix % 8:
                raise ValueError("prefix must cover segment 8 and be a multiple of eight")
            expected = [n for n in expected if n < prefix]
            records = records[:len(expected)]
        if not expected or len(records) != len(expected):
            raise ValueError(f"incomplete rotation at {serial}")
        phases[phase] += 1
        sampled.append(row["ns"])
        spent = Counter()
        for index, token in zip(expected, records):
            fields = token.split(",")
            if len(fields) != 9:
                raise ValueError("truncated measurement")
            if not re.fullmatch(r"[a-f0-9]{1,16}",fields[2]):
                raise ValueError("invalid shader")
            fields[2] = str(int(fields[2],16))
            pos, seg, shader, mixed, draws, elements, area, loads, ns = map(int, fields)
            if (pos != index or seg != labels[index] or mixed not in (0,1)
                    or min(shader,draws,elements,area,loads,ns) < 0):
                raise ValueError("invalid pass metadata")
            if rank and seg == 9:
                group = ("zero-draw" if not draws else "mixed" if mixed else
                         f"{shader:016x}" if shader else "unknown")
                ninth[group].append((phase, ns, draws, area))
            spent[seg] += ns
            by_draws[seg,min(draws,2)] += ns
            if spent[seg] > spans[seg-1][0]:
                raise ValueError("pass time exceeds segment")
            name = f"{shader:016x}" if shader else "unknown"
            if mixed:
                name = "mixed-first-" + name
            bins[seg,name].append((ns,draws,elements,area,loads))
        for seg in sections:
            totals[seg] += spans[seg-1][0]
    if len(phases) != 8 or not ordinary:
        raise ValueError("need full phase coverage and ordinary controls")
    lines = [f"Slot 3 ms | sampled {len(sampled)} {median(sampled)/1e6:.3f}"
             f" | ordinary {len(ordinary)} {median(ordinary)/1e6:.3f} | phases {dict(phases)}"]
    if prefix is not None:
        lines.append(f"First {prefix} passes only across both segments. Segment 9 is partial.")
    for seg in sections:
        ranked = sorted(((sum(x[0] for x in batch),key,batch)
                         for (s,key),batch in bins.items() if s==seg),reverse=True)
        lines.append(f"Segment {seg} | estimated passes {8*sum(r[0] for r in ranked)/len(sampled)/1e6:.3f}"
                     f" ms | mean span {totals[seg]/len(sampled)/1e6:.3f} ms")
        lines.append("Estimated ms by draw count | " + " | ".join(
            f"{label} {8*by_draws[seg,k]/len(sampled)/1e6:.3f}"
            for k,label in enumerate(("zero","one","multiple"))))
        lines.append("Shader | samples | est ms/frame | median us | draws | elements | scissor px | preceding loads")
        for total, key, batch in ranked[:12]:
            ns,draws,elements,area,loads = map(median,zip(*batch))
            lines.append(f"{key} {len(batch):5} {8*total/len(sampled)/1e6:7.3f} {ns/1e3:8.2f}"
                         f" {draws:5g} {elements:8g} {area:9.0f} {loads:4g}")
    if rank:
        lines.extend(rank_nine(ninth, phases))
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--prefix", type=int, help="restrict both runs to a complete prefix")
    parser.add_argument("--rank-nine", action="store_true", help="balance phases and pool mixed passes")
    parser.add_argument("--missing-serial", type=int, help="exclude a documented missing submission")
    args = parser.parse_args()
    folder = args.folder
    log = (folder/"cost.log").read_text()
    gaps, _ = latency_rows((folder/"latency.txt").read_text())
    from gpu_matrix import verified_frames
    frames = verified_frames(log,gaps[0][0],gaps[-1][1],args.missing_serial)
    print(analyze(frames,log,args.prefix,args.rank_nine))
