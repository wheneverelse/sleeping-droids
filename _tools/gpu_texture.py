"""Join texture invalidation metadata to retired segment-nine timing queries."""
import argparse
from collections import Counter, defaultdict, namedtuple
from pathlib import Path
import re
from statistics import median

from gpu_gaps import report as validate_gaps
from gpu_matrix import verified_frames
from harbour_frames import latency_rows

Load = namedtuple("Load", "id width height fmt shader tiled endian level max_level convert groups cause resolve age")
CAUSES = ("unobserved", "non-GPU", "other GPU", "covering resolve", "partial resolve", "page only")


def decode(tokens, count, groups):
    rows = [Load(*map(int, t.split(","))) for t in tokens]
    if len(rows) != count or sum(r.groups for r in rows) != groups:
        raise ValueError("load count or workgroup mismatch")
    for r in rows:
        if (min(r) < 0 or not min(r.id,r.width,r.height,r.groups) or r.tiled > 1
                or r.convert > 1 or r.cause >= len(CAUSES) or r.level > r.max_level
                or (r.cause >= 3) != bool(r.resolve) or (not r.resolve and r.age)):
            raise ValueError("invalid texture record")
    return rows


def join(frames, log):
    chosen = {f[-1]["serial"] for f in frames if len(f)==3 and f[-1]["draws"]>=2000
              and f[-1]["frame"]%5==0}
    details = {}
    for sn, pos, data in re.findall(r"\btex9=(\d+),(\d+) (.+)", log):
        key = int(sn),int(pos)
        if key[0] in chosen:
            if key in details:
                raise ValueError("duplicate texture row")
            details[key] = data.split()
    samples = defaultdict(list)
    for sn, data in re.findall(r"\bgaps9=(\d+) (.+)", log):
        if int(sn) not in chosen:
            continue
        for token in data.split():
            pos, mask, count, groups, buffers, images, barriers, clears, ns = map(int,token.split(","))
            if mask == 16 and groups >= 800 and count <= 4:
                rows = decode(details.pop((int(sn),pos), []), count, groups)
                samples[count,groups,buffers,images,barriers].append((ns,rows))
    if details or not samples:
        raise ValueError("missing or unmatched texture gaps")
    return samples


def summarize(samples):
    for pattern,batch in sorted(samples.items(),key=lambda item:-sum(n for n,_ in item[1])):
        print(f"Dispatches, groups, buffers, images, barriers {pattern} | {len(batch)} samples "
              f"| median {median(n for n,_ in batch)/1e3:.2f} us")
        for i,loads in enumerate(zip(*(r for _,r in batch)),1):
            layouts = Counter(tuple(r[1:11]) for r in loads)
            reasons = Counter(CAUSES[r.cause] for r in loads)
            generations = {r.resolve for r in loads if r.resolve}
            print(f"  {i} layouts {dict(layouts)} | IDs {len({r.id for r in loads})} | "
                  f"{dict(reasons)} | resolves {len(generations)} | ages {dict(Counter(r.age for r in loads))}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("markers", type=Path)
    parser.add_argument("--missing-serial", type=int)
    args = parser.parse_args()
    validate_gaps(args.folder, args.markers, args.missing_serial)
    gaps = latency_rows((args.folder/"latency.txt").read_text())[0]
    log = (args.folder/"cost.log").read_text()
    frames = verified_frames(log, gaps[0][0], gaps[-1][1], args.missing_serial)
    print("Layout fields: width height format shader tiled endian level max_level float_convert groups")
    summarize(join(frames,log))
