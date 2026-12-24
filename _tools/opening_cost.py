"""I-046. Compare sustained rendering after the first long display gap."""
import argparse
from pathlib import Path
from statistics import median, mean

from gpu_spans import select
from issue_timing import slot
from harbour_frames import latency_rows
from route_memory import verify
from route_trial import SECOND, events


def phases(gaps):
    stalls = [(a,b) for a,b,_ in gaps if b-a > SECOND]
    if len(stalls) != 1:
        raise ValueError('need one distinct load gap')
    a, b = stalls[0]
    if gaps[-1][1] < b + 28*SECOND:
        raise ValueError('opening capture ends too early')
    # Skip first-use spikes and the camera transition.
    return (b-a)/1e9, [('skyline', b+3*SECOND, b+16*SECOND),
                       ('following', b+23*SECOND, b+28*SECOND)]


def cluster_summary(samples):
    from collections import Counter
    counts = Counter(online for _,_,online,_ in samples)
    masks = ','.join(f'{mask}x{n}' for mask,n in sorted(counts.items()))
    peak = max(high for _,_,_,high in samples) / 1000
    return f'onlineSamples={masks} policy6PeakMHz={peak:g}'


def report(folder, markers, sensors, name):
    offset = events(markers.read_text().splitlines())[0]
    a, uptime, _, b = map(float,(sensors/'sync').read_text().split())
    if not 0 <= b-a < SECOND/10:
        raise ValueError('bad clock anchor')
    shift = (a+b)/2 - offset - uptime*SECOND
    clocks = []
    for line in (sensors/'clock.txt').read_text().splitlines():
        t, online, low, high, gpu = line.split()
        clocks.append((float(t)*SECOND+shift, int(gpu)/1e6,online,int(high)))
    command = sensors/'command.txt'
    observations = []
    if command.is_file():
        for line in command.read_text().splitlines():
            t, core, _ = line.split()
            observations.append((float(t)*SECOND+shift, int(core)))
    gaps = latency_rows((folder/'latency.txt').read_text())[0]
    stall, blocks = phases(gaps)
    frames = select((folder/'cost.log').read_text(),gaps[0][0],gaps[-1][1])
    verify(frames,name)
    yield f'load display gap {stall:.3f} s'
    for label, start, end in blocks:
        times = [(y-x)/1e6 for x,y,_ in gaps if start <= x and y <= end]
        pairs = [(prev[-1],f) for prev,f in zip(frames,frames[1:])
                 if start <= prev[-1]['issue'] and f[-1]['issue'] <= end and f[-1]['frame']%5]
        cores = [core for stamp,core in observations if start <= stamp <= end]
        if cores:
            yield f'{label} command thread last CPU 6 or 7 in {sum(c in (6,7) for c in cores)}/{len(cores)} samples'
        samples = [c for c in clocks if start <= c[0] <= end]
        mhz = [c[1] for c in samples]
        if len(pairs) < 60 or len(mhz) < 10 or sum(times)*1e6 < .9*(end-start):
            raise ValueError('insufficient opening samples')
        def total(k):
            return median(sum(r[k] for r in f) for _,f in pairs)
        def delta(k):
            return median(f[-1][k]-prev[k] for prev,f in pairs)/1e6
        second = [slot(f[0], f[1]) for _, f in pairs if len(f) == 3]
        if len(second) < 30:
            raise ValueError('insufficient second-submission intervals')
        def middle(key):
            return median(row[key] for row in second)/1e6
        yield (f'{label} fps={1000/mean(times):.2f} over50={sum(x>50 for x in times)}/{len(times)} '
               f'n={len(pairs)} draws={total("draws"):g} passes={total("passes"):g} '
               f'uploads={total("uploads"):g} MiB={total("bytes")/2**20:.2f} '
               f'cpu={delta("issueCpu"):.2f} gpu={total("ns")/1e6:.2f} '
               f'issue={delta("issue"):.2f} gpuMHz={median(mhz):g} {cluster_summary(samples)} '
               f'rgba={total("rgba"):g} pairsFast={total("pairsFast"):g} '
               f'secondN={len(second)} secondWall={middle("interval"):.2f} '
               f'secondCPU={middle("threadCpu"):.2f} secondGPU={middle("gpu"):.2f}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('sensors',type=Path)
    parser.add_argument('name',choices=['base','batch','both'])
    args = parser.parse_args()
    print(*report(args.folder,args.sensors/'selection.log',args.sensors,args.name),sep='\n')
