"""Count static instruction slots for selected pixel shaders in a private XESH cache."""
import argparse
from collections import Counter
from pathlib import Path
import struct


def inspect_slots(data):
    # ReXGlue format/ucode.h packs two 48-bit control words into each triple.
    if not data or len(data)%12:
        raise ValueError("invalid shader length")
    triples = list(struct.iter_unpack(">III", data))
    end = len(triples)
    slots = {}
    for i, (a,b,c) in enumerate(triples):
        if i >= end:
            break
        for word in (a | ((b&65535)<<32), (b>>16) | (c<<16)):
            if word>>44 not in (1,2,3,4,5,6,13,14):
                continue
            start, count = word&4095, (word>>12)&7
            if start <= i or start+count > len(triples):
                raise ValueError("invalid execution range")
            end = min(end,start)
            for k in range(count):
                pos = start+k
                fetch = (word>>(16+2*k))&1
                if slots.setdefault(pos,fetch) != fetch:
                    raise ValueError("conflicting instruction type")
    if not slots or min(slots)<end:
        raise ValueError("invalid control boundary")
    textures = Counter((triples[p][0]>>20)&31 for p,f in slots.items()
                       if f and triples[p][0]&31 == 1)
    return len(slots)-sum(slots.values()), sum(slots.values()), textures


def selected(cache, wanted):
    if cache[:8] != b"XESH\x20\x20\x12\x19":
        raise ValueError("unexpected XESH version")
    pos = 8
    while pos < len(cache):
        if pos+12 > len(cache):
            raise ValueError("partial shader header")
        key, size = struct.unpack_from("<QI",cache,pos)
        pos += 12
        end = pos+4*(size&0x7fffffff)
        if end>len(cache):
            raise ValueError("partial shader")
        if size>>31 and key in wanted:
            yield key, inspect_slots(cache[pos:end])
        pos = end


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("hashes", nargs="+", type=lambda x:int(x,16))
    args = parser.parse_args()
    missing = set(args.hashes)
    for key, (alu, fetch, textures) in selected(args.cache.read_bytes(),set(missing)):
        missing.discard(key)
        print(f"{key:016x} ALU {alu} fetch {fetch} texture {sum(textures.values())} slots {dict(textures)}")
    if missing:
        parser.error("some pixel shaders were not present")
