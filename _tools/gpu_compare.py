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


def compare(base, candidate):
    # Match the most constrained records first. Never choose on elapsed time.
    choices = []
    for i, a in enumerate(base):
        near = []
        for j, b in enumerate(candidate):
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


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline",type=Path)
    parser.add_argument("trial",type=Path)
    args=parser.parse_args()
    base,trial=eligible(args.baseline),eligible(args.trial)
    changes=compare(base,trial)
    print(f"Slot 3 matched {len(changes)} from {len(base)} baseline and {len(trial)} trial"
          f" | median delta {median(changes):+.3f} ms | faster {sum(t<0 for t in changes)}")
