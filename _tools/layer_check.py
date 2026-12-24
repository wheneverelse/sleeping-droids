"""Summarize a PID-filtered HarbourLayers diagnostic log."""
import argparse
from pathlib import Path
import re


def summarize(log):
    records = []
    armed = False
    for line in log.splitlines():
        if 'HarbourLayers' not in line:
            continue
        if 'armed=1' in line and not armed and not records:
            armed = True
            continue
        match = re.search(r'sample=(\d+) submission=(\d+) object=(\d+) firstMask=(\d+) '
                          r'firstPixels=(\d+) previous=(\d+) staleMask=(\d+) stalePixels=(\d+)$', line)
        if not armed or not match:
            raise ValueError("missing start, readback failure or malformed log")
        n, submission, obj, mask, count, matched, stale, changed = map(int,match.groups())
        if (n != len(records)+1 or not obj or n > 96 or
                submission <= (records[-1][0] if records else 0)):
            raise ValueError("missing or unordered samples")
        if (matched != int(bool(records and records[-1][1] == obj)) or
                (not matched and stale) or mask & 1):
            raise ValueError("invalid reference")
        for bits, pixels in ((mask,count),(stale,changed)):
            if bits >= 64 or not bits.bit_count() <= pixels <= bits.bit_count()*16384:
                raise ValueError("invalid layer or pixel count")
        records.append((submission,obj,count,changed if matched else None))
    if not records:
        raise ValueError("no eligible samples")
    lines = []
    for label,index in [('Broadcast first layer',2),('Previous sample',3)]:
        counts = [r[index] for r in records if r[index] is not None]
        if counts:
            lines.append(f'{label} | changed {sum(bool(x) for x in counts)}/{len(counts)} | '
                         f'max pixels {max(counts)} | total pixels {sum(counts)}')
        else:
            lines.append(f'{label} | no comparable samples')
    return '\n'.join(lines)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path)
    print(summarize(parser.parse_args().log.read_text()))
