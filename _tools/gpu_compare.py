"""Cross-check independently captured dock windows at similar draw and pass counts."""
import argparse
from pathlib import Path
from statistics import median

from gpu_spans import select
from harbour_frames import latency_rows


def eligible(folder):
    gaps, _ = latency_rows((folder/"latency.txt").read_text())
    frames = select((folder/"cost.log").read_text(),gaps[0][0],gaps[-1][1])
    return [f[2] for f in frames if len(f)==3 and f[2]["draws"]>=2000 and f[2]["frame"]%5]


def compare(base, candidate, *, max_offset_ns=None):
    # Match by workload and optionally by position on a timed route, never by GPU cost.
    choices = []
    for i, a in enumerate(base):
        near = []
        for j, b in enumerate(candidate):
            if max_offset_ns is not None and abs(a["offset"] - b["offset"]) > max_offset_ns:
                continue
            d = abs(b["draws"]-a["draws"])
            p = abs(b["passes"]-a["passes"])
            if d <= 10 and p <= 10:
                near.append((d+p,j))
        choices.append((len(near),i,sorted(near)))
    used = set()
    changes = []
    for _, i, near in sorted(choices):
        for _, j in near:
            if j in used:
                continue
            used.add(j)
            changes.append((candidate[j]["ns"]-base[i]["ns"])/1e6)
            break
    if not changes:
        raise ValueError("no matched ordinary submissions")
    return changes


def bracket(early, middle, late):
    """Match three windows without reuse and interpolate the two outer costs."""
    def distance(a, b):
        draws = abs(a["draws"] - b["draws"])
        passes = abs(a["passes"] - b["passes"])
        return draws + passes if max(draws, passes) <= 10 else None

    choices = []
    for i, center in enumerate(middle):
        left = [(j, distance(row, center)) for j, row in enumerate(early)
                if row["issue"] < center["issue"]]
        right = [(k, distance(row, center)) for k, row in enumerate(late)
                 if row["issue"] > center["issue"]]
        left = sorted((d, j) for j, d in left if d is not None)
        right = sorted((e, k) for k, e in right if e is not None)
        choices.append((len(left) * len(right), i, left, right))

    used_left, used_right = set(), set()
    changes = []
    for _, i, left, right in sorted(choices):
        best = None
        for d, j in left:
            if j in used_left:
                continue
            if best and d >= best[0]:
                break
            for e, k in right:
                if best and d + e >= best[0]:
                    break
                if k in used_right:
                    continue
                f = distance(early[j], late[k])
                if f is not None and (not best or d + e + f < best[0]):
                    best = (d + e + f, j, k)
        if best:
            _, j, k = best
            used_left.add(j)
            used_right.add(k)
            a, b, c = early[j], middle[i], late[k]
            weight = (b["issue"] - a["issue"]) / (c["issue"] - a["issue"])
            predicted = a["ns"] + weight * (c["ns"] - a["ns"])
            changes.append((predicted - b["ns"]) / 1e6)
    if not changes:
        raise ValueError("no matched chronological triples")
    return changes


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline",type=Path)
    parser.add_argument("trial",type=Path)
    parser.add_argument("--repeat-trial", type=Path,
                        help="third window for a trial, baseline, trial sequence in one process")
    args=parser.parse_args()
    base,trial=eligible(args.baseline),eligible(args.trial)
    if args.repeat_trial:
        changes = bracket(trial, base, eligible(args.repeat_trial))
        print(f"Slot 3 triples {len(changes)} | median trial minus baseline {median(changes):+.3f} ms"
              f" | faster {sum(t < 0 for t in changes)}")
        raise SystemExit(0)
    changes=compare(base,trial)
    print(f"Slot 3 matched {len(changes)} from {len(base)} baseline and {len(trial)} trial"
          f" | median delta {median(changes):+.3f} ms | faster {sum(t<0 for t in changes)}")
