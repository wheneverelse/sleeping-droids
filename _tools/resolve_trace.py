"""Validate I-037 HarbourResolve journals and summarize frame-local resolve sources."""
import argparse
from collections import defaultdict
from pathlib import Path
import re

FIELDS = {
    "write": ("f i shader w h groups owners single owner resource depth samples pitch origin "
              "priorWrite priorCompute src srcPitch srcX srcY dst number bias endian swap "
              "array dstPitch dstX dstY select size clear scaled").split(),
    "read": "f i bytes w h pitch size overlaps latest covers same age".split(),
    "end": "f count loads".split(),
}
FLAGS = set("single depth origin priorWrite priorCompute swap array clear scaled covers same".split())
TAG = re.compile(r"\bHarbourResolve\s*:")
# Xenos ColorRenderTargetFormat and ColorFormat use different RGBA16 codes.
RGBA16_SRC, RGBA16_DST = 5, 26


def decode(payload):
    tokens = payload.split()
    if not tokens or tokens[0] not in FIELDS:
        raise ValueError("unknown resolve record")
    kind = tokens[0]
    row = {}
    for token in tokens[1:]:
        key, _, value = token.partition("=")
        if key in row or not re.fullmatch(r"-?[0-9]+" if key == "bias" else r"[0-9]+", value):
            raise ValueError("malformed resolve field")
        row[key] = int(value)
        if key in FLAGS and row[key] > 1:
            raise ValueError("invalid resolve flag")
    if row.keys() != set(FIELDS[kind]):
        raise ValueError("missing or unexpected resolve fields")
    return kind, row


def parse(log):
    frames = []
    writes, reads = [], []
    current = None
    for line in log.splitlines():
        tag = TAG.search(line)
        if not tag:
            continue
        kind, row = decode(line[tag.end():])
        frame = row["f"]
        if current is None:
            if frame % 15 or (frames and frame != frames[-1][0] + 15):
                raise ValueError("invalid frame cadence")
            current = frame
        if frame != current:
            raise ValueError("incomplete frame before next frame")
        if kind == "end":
            if (row["count"], row["loads"]) != (len(writes), len(reads)):
                raise ValueError("end count mismatch")
            frames.append((frame, writes, reads))
            current, writes, reads = None, [], []
        elif kind == "write":
            if row["i"] != len(writes) + 1:
                raise ValueError("nonsequential write id")
            if row["single"] and row["owners"] != 1:
                raise ValueError("inconsistent single owner")
            if row["priorWrite"] and row["priorCompute"]:
                raise ValueError("conflicting prior access")
            writes.append(row)
        else:
            if row["i"] != len(reads) + 1:
                raise ValueError("nonsequential read id")
            latest = row["latest"]
            if latest:
                if not 1 <= row["overlaps"] <= latest <= len(writes) or row["age"] != len(writes) - latest:
                    raise ValueError("invalid latest write or age")
            elif any(row[k] for k in ("overlaps", "covers", "same", "age")):
                raise ValueError("invalid read without latest write")
            reads.append((row, writes[latest - 1] if latest else None))
    if current is not None or not frames:
        raise ValueError("incomplete frame or no resolve frames")
    return frames


def metadata(row):
    return " ".join(f"{key}={value}" for key, value in row.items())


LIGHTING = dict(shader=7, w=1200, h=704, groups=3344, owners=1, single=1,
                resource=3, depth=0, samples=0, pitch=15, origin=1,
                src=3, srcPitch=15, srcX=0, srcY=0, dst=26, number=2, bias=-5,
                endian=1, swap=0, array=0, dstPitch=1216, dstX=0, dstY=0,
                select=0, size=6848512, clear=0, scaled=0)


def lighting_shape(row):
    # This is an analysis filter. Actual descriptors and bounds still need runtime checks.
    return all(row[k] == v for k, v in LIGHTING.items())


def describe_read(read, write):
    line = "read " + metadata(read)
    if write is None:
        return line + " | no overlapping write"
    source = write["src"] == RGBA16_SRC and not write["depth"]
    fmt = write["dst"] == RGBA16_DST
    extent = (read["covers"] and read["same"] and not write["dstX"] and not write["dstY"]
              and (write["w"], write["h"], write["dstPitch"], write["size"]) ==
              (read["w"], read["h"], read["pitch"], read["size"]))
    resource_match = write["owners"] == 1 and write["resource"] == write["src"]
    return (f"{line} | write {metadata(write)} | sourceMatch={int(source)} "
            f"formatMatch={int(fmt)} extentMatch={int(extent)} "
            f"resourceMatchesSrc={int(resource_match)}")


def ownership(rows):
    single = [w for w in rows if w["owners"] == 1 and w["single"]]
    matched = [w for w in single if w["origin"] and w["pitch"] == w["srcPitch"]]
    return (f"writes={len(rows)} single={len(single)} pitch+origin={len(matched)} "
            f"matched priorWrite={sum(w['priorWrite'] for w in matched)} "
            f"priorCompute={sum(w['priorCompute'] for w in matched)} | "
            f"all priorWrite={sum(w['priorWrite'] for w in rows)} "
            f"priorCompute={sum(w['priorCompute'] for w in rows)}")


# I-056. Values are (source tile pitch, destination pitch, extent bytes, groups).
DEPTH_SHAPES = {
    (600,352): (8,608,856064,440),
    (1200,352): (15,1216,1712128,836),
    (960,960): (12,960,3686400,1800),
    (1200,704): (15,1216,3424256,1672),
}


def depth_shape(w):
    shape = DEPTH_SHAPES.get((w['w'],w['h']))
    if not shape:
        return False
    pitch, dst_pitch, size, groups = shape
    expected = dict(shader=0, owners=1, single=1, resource=0, depth=1, samples=0,
                    pitch=pitch, origin=1, priorWrite=1, priorCompute=0, src=0,
                    srcPitch=pitch, srcX=0, srcY=0, dst=22, number=0, bias=0,
                    endian=2, swap=0, array=0, dstPitch=dst_pitch, dstX=0,
                    dstY=0, select=0, size=size, clear=0, scaled=0, groups=groups)
    return all(w[k] == v for k,v in expected.items())


def depth_summary(frames):
    rows = [[w for w in writes if depth_shape(w)] for _,writes,_ in frames]
    sizes = [sum(w['size'] for w in matches) for matches in rows]
    return (f'depth candidates={sum(map(len,rows))} '
            f'per frame={min(map(len,rows))}..{max(map(len,rows))} '
            f'guest extent bytes per frame={min(sizes)}..{max(sizes)}')


SCREEN = dict(shader=0, w=1280, h=720, groups=1800, owners=1, single=1,
              resource=0, depth=0, samples=0, pitch=16, origin=1, priorWrite=1,
              priorCompute=0, src=0, srcPitch=16, srcX=0, srcY=0, dst=6, number=0,
              bias=0, endian=0, swap=1, array=0, dstPitch=1280, dstX=0, dstY=0,
              select=0, size=3768320, scaled=0)


def screen_shape(row):
    # The resolve still runs the original clear, if requested.
    return all(row[k] == v for k,v in SCREEN.items())


def extent_summary(frames):
    groups = defaultdict(list)
    fields = 'depth shader src dst endian swap w h'.split()
    screen_counts = []
    for _,writes,_ in frames:
        screen_counts.append(sum(map(screen_shape,writes)))
        for w in writes:
            groups[tuple(w[k] for k in fields)].append(w['size'])
    yield f'screen candidates={sum(screen_counts)} per frame={min(screen_counts)}..{max(screen_counts)}'
    for key,sizes in sorted(groups.items(),key=lambda pair:-sum(pair[1])):
        yield (f'extent per frame={sum(sizes)/len(frames):.0f} writes={len(sizes)} ' +
               metadata(dict(zip(fields,key))))


def report(log):
    frames = parse(log)
    writes = [w for _, batch, _ in frames for w in batch]
    targets = [(r, w) for _, _, reads in frames for r, w in reads
               if (r["w"], r["h"], r["bytes"]) == (1200, 704, 8)]
    lines = [f"frames={len(frames)} reads={sum(len(r) for _, _, r in frames)} "
             f"1200x704 RGBA16 reads={len(targets)} joined={sum(w is not None for _, w in targets)}"]
    lines.extend(describe_read(r, w) for r, w in targets)
    lighting = [(r, w) for r, w in targets if w and lighting_shape(w)
                and r["covers"] and r["same"] and r["pitch"] == w["dstPitch"]
                and r["size"] == w["size"]]
    lines.append(f"lighting matches={len(lighting)} priorWrite={sum(w['priorWrite'] for r,w in lighting)}")
    lines.append(f"lighting writes={sum(map(lighting_shape, writes))} "
                 f"reads with multiple overlaps={sum(r['overlaps'] > 1 for r,w in lighting)}")
    lines.append(depth_summary(frames))
    lines.extend(extent_summary(frames))
    lines.append("all " + ownership(writes))
    shapes = defaultdict(list)
    keys = "src shader depth resource samples dst w h groups".split()
    for w in writes:
        shapes[tuple(w[k] for k in keys)].append(w)
    for shape, rows in sorted(shapes.items(), key=lambda item: -len(item[1])):
        lines.append(metadata(dict(zip(keys, shape))) + " | " + ownership(rows))
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("selection", type=Path)
    args = parser.parse_args()
    print(report(args.selection.read_text()))
