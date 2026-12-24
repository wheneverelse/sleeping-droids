"""Align Odin CPU policies and total per-core busy ticks with I-045 legs."""
import argparse
from pathlib import Path
from statistics import median

from route_trial import SECOND, events


def ticks(lines):
    result = []
    for line in lines:
        label, *values = line.split()
        if label == "t":
            result.append((float(values[0]), {}))
        else:
            if not result or len(values) < 8 or not label.startswith('cpu'):
                raise ValueError("invalid cpu tick line")
            core = int(label[3:])
            fields = list(map(int, values[:8]))
            # user + nice already include guest ticks. Count iowait as idle.
            result[-1][1][core] = (sum(fields), fields[3] + fields[4])
    return result


def busy(samples, cores):
    active = total = 0
    for (_, before), (_, after) in zip(samples, samples[1:]):
        for i in cores:
            if i not in before or i not in after:
                continue
            elapsed = after[i][0] - before[i][0]
            idle = after[i][1] - before[i][1]
            if not 0 <= idle <= elapsed:
                continue
            active += elapsed - idle
            total += elapsed
    return f"{100*active/total:.1f}%" if total else "unavailable"


def report(folder):
    _, _, markers, _ = events((folder/'selection.log').read_text().splitlines())
    if [m for _, m in markers] != ['start', 'end']*2:
        raise ValueError('missing leg markers')
    a, elapsed, _, b = map(float, (folder/'sync').read_text().split())
    if not 0 <= b-a < SECOND/10:
        raise ValueError('bad clock anchor')
    anchor = (a+b)/2/SECOND - elapsed
    times = [stamp/SECOND-anchor for stamp,_ in markers]
    clocks = []
    for line in (folder/'clock.txt').read_text().splitlines():
        t, online, lo, hi, gpu = line.split()
        clocks.append((float(t), online, int(lo)/1000, int(hi)/1000, int(gpu)/1e6))
    usage = ticks((folder/'load.txt').read_text().splitlines())
    thread = folder/'command.txt'
    commands = []
    if thread.exists():
        for line in thread.read_text().splitlines():
            t, core, _ = line.split()
            commands.append((float(t), int(core)))
    phases = [('pre-route sample', max(usage[0][0], clocks[0][0]), times[0]-15),
              ('dock', times[0]-3, times[0]), ('leg1', times[0], times[1]),
              ('leg2', times[2], times[3])]
    for label, start, end in phases:
        window = [row for row in clocks if start <= row[0] <= end]
        samples = [row for row in usage if start <= row[0] <= end]
        if not window or len(samples)<2:
            raise ValueError('no sensor coverage for '+label)
        low = [r[2] for r in window if r[2]]
        high = [r[3] for r in window if r[3]]
        gpu = [r[4] for r in window]
        def summary(nums):
            if not nums:
                return 'offline'
            return f'{min(nums):g}/{median(nums):g}/{max(nums):g}'
        recent = [core for t, core in commands if start <= t <= end]
        placement = ''
        if recent:
            placement = f' command last on 6-7={sum(i in (6,7) for i in recent)}/{len(recent)}'
        yield (f'{label} clocks MHz min/median/max low={summary(low)} high={summary(high)} '
               f'GPU={summary(gpu)} online 0-7={sum(r[1]=="0-7" for r in window)}/{len(window)} '
               f'busy 0-5={busy(samples,range(6))} 6={busy(samples,[6])} 7={busy(samples,[7])}{placement}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    print(*report(parser.parse_args().folder), sep='\n')
