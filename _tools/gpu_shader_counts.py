"""Count static instruction slots for selected pixel shaders in a private XESH cache."""
import argparse
from collections import Counter
from pathlib import Path
import struct


def instructions(data):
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
    return triples, slots


def inspect_slots(data):
    triples, slots = instructions(data)
    textures = Counter((triples[p][0]>>20)&31 for p,f in slots.items()
                       if f and triples[p][0]&31 == 1)
    return len(slots)-sum(slots.values()), sum(slots.values()), textures


def shader_data(cache, wanted, pixel):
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
        if bool(size>>31) == pixel and key in wanted:
            yield key, cache[pos:end]
        pos = end


def selected(cache, wanted):
    for key, data in shader_data(cache, wanted, True):
        yield key, inspect_slots(data)


def vertex_fetches(data):
    triples, slots = instructions(data)
    for slot, fetch in sorted(slots.items()):
        a, b, c = triples[slot]
        if not fetch or a & 31:
            continue
        offset = (c >> 8) & 0x7fffff
        if offset & 0x400000:
            offset -= 0x800000
        if b & (1 << 30):
            yield f'mini offset={offset}'
        else:
            source = f'r{(a >> 5) & 63}.{"xyzw"[a >> 30]}'
            constant = ((a >> 20) & 31)*3 + ((a >> 25) & 3)
            yield (f'full slot={constant} stride={c & 255} offset={offset} '
                   f'src={source} relative={(a >> 11) & 1} predicated={b >> 31}')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("hashes", nargs="+", type=lambda x:int(x,16))
    parser.add_argument('--vertex', action='store_true', help='show vertex fetch sources in dwords')
    args = parser.parse_args()
    missing = set(args.hashes)
    if args.vertex:
        for key, data in shader_data(args.cache.read_bytes(), set(missing), False):
            missing.discard(key)
            print(f'{key:016x}', *vertex_fetches(data), sep=' | ')
        if missing:
            parser.error('some vertex shaders were not present')
        parser.exit()
    for key, (alu, fetch, textures) in selected(args.cache.read_bytes(),set(missing)):
        missing.discard(key)
        print(f"{key:016x} ALU {alu} fetch {fetch} texture {sum(textures.values())} slots {dict(textures)}")
    if missing:
        parser.error("some pixel shaders were not present")
