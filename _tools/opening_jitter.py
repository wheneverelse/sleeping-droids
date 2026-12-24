"""I-057. Compare adjacent ordinary frames in the same shot and experiment arm."""
import argparse
from pathlib import Path
from statistics import median

from issue_timing import slot
from opening_focus import ordinary_pairs, phases, read_capture


def waits(previous, row):
    spans = {}
    for kind in ('ring','reg','fence'):
        wall,cpu = row[kind+'Ns'],row[kind+'Cpu']
        if min(wall,cpu)<0 or cpu-wall>100_000:
            raise ValueError('bad wait timer')
        spans[kind] = max(0,wall-cpu)
    if row['schedOk'] and previous['schedOk']:
        queued = row['queuedNs']-previous['queuedNs']
        if queued < 0:
            raise ValueError('scheduler counter went backwards')
        spans['queued'] = queued
    return spans


def breakdown(frames, start, end):
    ordinary = list(ordinary_pairs(frames,start,end))
    samples = [f for _,f in ordinary]
    remainder = [f[-1]['issue']-prev[-1]['issue']-waits(f[1],f[2])['reg']
                 for prev,f in ordinary]
    yield (f'issue minus third WAIT_REG_MEM off-CPU median={median(remainder)/1e6:.3f} ms '
           f'within 30 FPS period={sum(x*30 <= 1_000_000_000 for x in remainder)}/{len(remainder)}')
    for i in (1,2):
        data = [waits(f[i-1],f[i]) for f in samples]
        keys = ('ring','reg','fence','queued')
        for key in keys:
            vals = sorted(r[key] for r in data if key in r)
            if vals:
                yield (f'slot {i+1} {key} {len(vals)}/{len(data)} median={median(vals)/1e6:.3f} '
                       f'p95={vals[(95*len(vals)-1)//100]/1e6:.3f} mean={sum(vals)/len(vals)/1e6:.3f}')
            else:
                yield f'slot {i+1} {key} unavailable'


def pairs(frames, start, end):
    rows = {}
    for previous, frame in ordinary_pairs(frames, start, end):
        a,b = previous[-1],frame[-1]
        if a['frame'] % 5 == 0:
            continue
        rows[b['frame']] = (frame, dict(
            wall=b['issue']-a['issue'], cpu=b['issueCpu']-a['issueCpu'],
            gpuSum=sum(r['ns'] for r in frame), second=frame[1]['issue']-frame[0]['issue'],
            **slot(frame[1],b), **(waits(frame[1],b) if 'ringNs' in b else {})))
    for n,(f,left) in rows.items():
        if n%2 or n+1 not in rows:
            continue
        g,right = rows[n+1]
        if any(f[-1].get(k) != g[-1].get(k) for k in ('depth8On','zOn')):
            continue
        if max(abs(a['draws']-b['draws']) for a,b in zip(f,g,strict=True)) > 10:
            continue
        yield sorted((left,right),key=lambda r:r['wall'])


def report(frames, gaps):
    for name,start,end in phases(gaps)[1]:
        observations = list(pairs(frames,start,end))
        if not observations:
            raise ValueError(f'no matched pairs for {name}')
        keys = ('wall','cpu','gpuSum','second','interval','threadCpu','replay',
                'priorSubmit','remainderResidual')
        if 'ringNs' in frames[0][0]:
            keys += tuple(k for k in ('ring','reg','fence','queued')
                          if all(k in r for pair in observations for r in pair))
            for line in breakdown(frames,start,end):
                yield name + ' ' + line
        higher = sum(b['remainderResidual'] > a['remainderResidual'] for a,b in observations)
        yield f'{name} {len(observations)} pairs higherResidual={higher} slower minus faster median ms ' + ' '.join(
            f'{key}={median(b[key]-a[key] for a,b in observations)/1e6:+.3f}' for key in keys)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    args = parser.parse_args()
    frames,gaps,_ = read_capture(args.folder)
    print(*report(frames,gaps),sep='\n')
