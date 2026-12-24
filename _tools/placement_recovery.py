"""I-086. Audit temporary CPU moves and describe the next ten complete frames."""
import argparse
from pathlib import Path
from statistics import median

from fixed_cost import verify
from gpu_seven import verified_window
from gpu_rank9 import opening_prefix
from harbour_frames import latency_rows


def journal(log):
    moves = {}
    threads = set()
    samples = 0
    for line in log.splitlines():
        prefix, tag, data = line.partition('HarbourPlace: ')
        if not tag:
            continue
        threads.add(tuple(prefix.split()[-3:-1]))
        r = {k:int(v) for k,v in (item.split('=') for item in data.split())}
        if 'sample' in r:
            samples += 1
            continue
        f = r['move']
        if (r['restore'] or not 0 <= r['from'] < 6 or r['to'] not in (6,7)
                or r['cost'] <= 0 or (moves and f-max(moves) < 32)):
            raise ValueError(f'unexpected move or failed restoration at {f}')
        moves[f] = r
    if len(threads) != 1 or not samples:
        raise ValueError('expected placement samples on one thread')
    return threads.pop(), moves


def recovery(frames, moves):
    for i, frame in enumerate(frames):
        f = frame[-1]['frame']
        if f not in moves:
            continue
        window = frames[i:i+11]
        if len(window) != 11 or any(
                len(b) != 3 or b[0]['serial'] != a[-1]['serial']+1 or
                b[-1]['frame'] != a[-1]['frame']+1 for a,b in zip(window,window[1:])):
            yield f'move={f} incomplete'
            continue
        def intervals(key):
            return [(b[-1][key]-a[-1][key])/1e6 for a,b in zip(window,window[1:])]
        issue = intervals('issue')
        yield (f'move={f} cost_us={moves[f]["cost"]/1000:.1f} '
               f'next10 median CPU={median(intervals("issueCpu")):.2f} '
               f'issue={median(issue):.2f} ms over35={sum(t>35 for t in issue)}')


def off_cpu(frames):
    spans = []
    for prev,cur in zip(frames,frames[1:]):
        if (len(cur) != 3 or cur[-1]['draws'] < 2000 or
                prev[-1]['serial']+1 != cur[0]['serial']):
            continue
        values = [(b['issue']-a['issue']-(b['issueCpu']-a['issueCpu']))/1e6
                  for a,b in zip([prev[-1]]+cur,cur)]
        spans.append([sum(values),*values])
    if not spans:
        return 'no heavy frames'
    return (f'heavy n={len(spans)} off CPU median ms total then submissions '
            + ' '.join(f'{median(k):.3f}' for k in zip(*spans)))


def report(folder, sensors, missing=None):
    thread,moves = journal((sensors/'selection.log').read_text())
    gaps = latency_rows((folder/'latency.txt').read_text())[0]
    yield f'full log moves={len(moves)}'
    for name,log,start,end,hole in (
            ('opening',opening_prefix((sensors/'edges.log').read_text()),0,2**63-1,None),
            ('dock route',(folder/'cost.log').read_text(),gaps[0][0],gaps[-1][1],missing)):
        if {tuple(s.split('HarbourGPU:')[0].split()[-3:-1]) for s in log.splitlines()
                if 'HarbourGPU: serial=' in s} != {thread}:
            raise ValueError('GPU and placement thread mismatch')
        frames = verified_window(log,start,end,hole)
        verify(frames,False)
        yield f'{name} frames {frames[0][0]["frame"]} to {frames[-1][0]["frame"]}'
        yield off_cpu(frames)
        yield from recovery(frames,moves)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('sensors',type=Path)
    p.add_argument('--missing-serial',dest='missing',type=int)
    print(*report(**vars(p.parse_args())),sep='\n')
