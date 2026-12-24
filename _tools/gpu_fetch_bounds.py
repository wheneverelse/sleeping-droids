"""I-076. Screen a405 vertex fetch estimates against adjacent upload destinations."""
import argparse
from collections import Counter
from pathlib import Path
import re
import struct

from gpu_packet import packets, analyze
from gpu_matrix import verified_frames
from gpu_nine import verify_paths
from gpu_overlap import screens
from harbour_frames import latency_rows
from route_pair import validate

TARGET = 0xa405546194810226
KEYS = 'hits auto dma16 dma32 other invalid constants high stream94 stream95 both clear divisor bias same'.split()


def decode(log):
    data = {}
    for key, text in re.findall(r'\bfetchbounds=(\d+) (.+)', log):
        serial = int(key)
        if serial in data or len(text.split()) != 2:
            raise ValueError('duplicate or missing fetch groups')
        entries = []
        for token in text.split():
            values = list(map(int, token.split(',')))
            if len(values) != len(KEYS) or min(values) < 0 or max(values) > 0xffffffff:
                raise ValueError('malformed fetch counters')
            n = values[0]
            if (sum(values[1:5]) != n or sum(values[5:7])+sum(values[8:12]) != n or
                    values[7] > n or not int(bool(n)) <= values[14] <= n or
                    values[4] > values[5]):
                raise ValueError('inconsistent fetch counts')
            entries.append(dict(zip(KEYS, values)))
        data[serial] = entries
    return data


def as_float(bits):
    return struct.unpack('<f', struct.pack('<I', bits))[0]


def window(label, frames, screen, journal, fetch):
    yield from analyze(label, frames, screen, journal)
    totals = [Counter(), Counter()]
    constants = [Counter(), Counter()]
    count = 0
    for f in frames:
        if len(f) != 3 or f[-1]['frame'] % 5 == 0:
            continue
        count += 1
        for r in f:
            key = r['serial']
            if key in fetch and key not in journal:
                raise ValueError('fetch record without candidate data')
            for i, (reasons, first, hits) in enumerate(journal.get(key, [])):
                entry = fetch[key][i] if key in fetch else {}
                n = entry.get('hits', 0)
                if (n > reasons['candidate'] or (first == TARGET and n != hits)
                        or (first != TARGET and n + hits > reasons['candidate'])):
                    raise ValueError('inconsistent predecessor count')
                totals[i]['pairs'] += reasons['candidate']
                if n:
                    totals[i].update({k:entry[k] for k in KEYS[:12]})
                    constants[i][entry['divisor'], entry['bias']] += entry['same']
    for group, row, samples in zip(('d4e6','bd21'), totals, constants):
        yield (f'{group} pairs={row["pairs"]} ' + ' '.join(f'{k}={row[k]}' for k in KEYS[:12])
               + f' disjoint/frame={row["clear"]/count:.3f}')
        for (d, b), hits in samples.most_common(6):
            yield f'  observed divisor={as_float(d):.9g} bias={as_float(b):.9g} n={hits}'
        yield f'  unclassified constant pairs={row["hits"]-sum(samples.values())}'


def report(folder, sensors, missing=None, missing_fetch=None):
    gaps = latency_rows((folder/'latency.txt').read_text())[0]
    log = (folder/'cost.log').read_text()
    frames = verified_frames(log, gaps[0][0], gaps[-1][1], missing)
    verify_paths(frames, 'combo')
    if any(r['privateBytes'] for f in frames for r in f):
        raise ValueError('unexpected private index activity')
    _, times, _ = validate((sensors/'selection.log').read_text(), True)
    if times[0]-gaps[0][0] < 15e9 or times[-1] > gaps[-1][1]:
        raise ValueError('incomplete route')
    screen, journal, fetch = screens(log), packets(log), decode(log)
    if missing_fetch is not None:
        lost = [f for f in frames if any(r['serial']==missing_fetch for r in f)]
        if (len(lost)!=1 or missing_fetch in fetch or
                not any(first==TARGET and hits for _,first,hits in journal.get(missing_fetch, []))):
            raise ValueError('expected a missing fetch record for a confirmed predecessor')
        frames.remove(lost[0])
        yield f'Excluded frame {lost[0][0]["frame"]} for missing fetch record {missing_fetch}'
    for label, start, end in [('dock', gaps[0][0], times[0]), ('leg1', *times[:2]), ('leg2', *times[2:])]:
        selected = [f for f in frames if start <= f[0]['issue'] and f[-1]['issue'] <= end]
        yield from window(label, selected, screen, journal, fetch)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('sensors', type=Path)
    parser.add_argument('--missing-serial', type=int)
    parser.add_argument('--missing-fetch', type=int)
    args = parser.parse_args()
    print(*report(args.folder, args.sensors, args.missing_serial, args.missing_fetch), sep='\n')
