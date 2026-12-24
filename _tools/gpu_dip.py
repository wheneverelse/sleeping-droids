"""I-078. Align sampled GPU clocks with second-leg work and presentation gaps."""
import argparse
from pathlib import Path
from statistics import mean
from gpu_matrix import verified_frames
from gpu_merge import records
from harbour_frames import latency_rows
from opening_retry import clock_samples
from route_pair import validate
from route_clocks import ticks, busy
from route_trial import SECOND


def timeline(gaps, clocks, rows, start, end):
    # Bin by the start of the interval, independently on each timeline.
    # An issued frame need not be the frame presented at the same instant.
    lo, hi = start - SECOND, end + SECOND
    if gaps[0][0] > lo or gaps[-1][1] < hi:
        raise ValueError('short presentation window')
    if any(a[0] >= b[0] for a, b in zip(clocks, clocks[1:])):
        raise ValueError('unordered clock samples')
    while lo < hi:
        stop = min(lo + SECOND / 2, hi)
        if hi - stop < SECOND / 4:
            stop = hi
        rates = [v for t,v in clocks if lo <= t < stop]
        frames = [r for r in rows if lo <= r['start'] < stop]
        spans = [b-a for a,b,*_ in gaps if lo <= a < stop]
        if not rates or min(rates) <= 0 or not spans or not frames:
            raise ValueError('missing samples in second-leg window')
        yield dict(t=(lo-start)/SECOND, low=min(rates), high=max(rates),
                   slow=sum(v > 50e6 for v in spans), n=len(frames),
                   draws=mean(sum(r['draws']) for r in frames),
                   **{k:mean(r[k] for r in frames) for k in
                      ('merged','passes','gpu','gpu3','cpu','interval')})
        lo = stop


def core_windows(sensors, clocks, start, end, gaps=None):
    # Align tick endpoints to the same uptime origin used by clock_samples.
    policy = (sensors/'clock.txt').read_text().splitlines()
    shift = clocks[0][0] - float(policy[0].split()[0])*SECOND
    samples = ticks((sensors/'load.txt').read_text().splitlines())
    for a,b in zip(samples, samples[1:]):
        t,u = (sample[0]*SECOND + shift for sample in (a,b))
        if t < start or u > end:
            continue
        rates = [float(line.split()[3])/1000 for line,(stamp,_) in zip(policy,clocks)
                 if t <= stamp < u]
        if not rates or not 0 < u-t < SECOND:
            raise ValueError('incomplete CPU policy window')
        for core in (6,7):
            if (core not in a[1] or core not in b[1] or
                    b[1][core][0] <= a[1][core][0] or
                    busy([a,b], [core]) == 'unavailable'):
                raise ValueError('missing fast core ticks')
        if gaps is not None:
            if not all(busy([a,b],[i]) == '0.0%' for i in (6,7)):
                continue
            slow = sum(y-x > 50e6 for x,y,*_ in gaps if t <= x < u)
            yield (f'idle fast cores at {(t-gaps[0][0])/SECOND:.2f}s '
                   f'for {(u-t)/SECOND:.2f}s over50={slow}')
            continue
        yield (f'{(t-start)/SECOND:+.2f} to {(u-start)/SECOND:+.2f} '
               f'policy6_MHz={min(rates):g}-{max(rates):g} '
               f'busy_0_5={busy([a,b],range(6))} busy_6={busy([a,b],[6])} '
               f'busy_7={busy([a,b],[7])}')


def stall_context(sensors, gaps, clocks, frames):
    """Correlate intervals and nearby submissions without inferring present IDs."""
    shift = clocks[0][0] - float((sensors/'clock.txt').read_text().split()[0])*SECOND
    thread = sensors/'command.txt'
    last = []
    if thread.exists():
        for line in thread.read_text().splitlines():
            uptime, cpu, _ = line.split()
            last.append((float(uptime)*SECOND+shift, int(cpu)))
    for a,b,*_ in gaps:
        if b-a <= 50_000_000:
            continue
        rates = [v for t,v in clocks if abs(t-a)<300_000_000]
        cpus = [v for t,v in last if abs(t-a)<300_000_000]
        modes = sorted({f[-1]['vectorMode'] for f in frames if
                        a-200_000_000 <= f[-1]['issue'] < b and 'vectorMode' in f[-1]})
        yield (f'gap at {(a-gaps[0][0])/SECOND:.3f}s duration={(b-a)/1e6:.2f}ms '
               f'nearby_MHz={rates} last_CPUs={cpus} nearby_vector_modes={modes}')


def report(folder, sensors, control, missing=None):
    gaps = latency_rows((folder/'latency.txt').read_text())[0]
    frames = verified_frames((folder/'cost.log').read_text(), gaps[0][0], gaps[-1][1], missing)
    _,times,_ = validate((sensors/'selection.log').read_text(), True)
    clocks = list(clock_samples(sensors))
    rows = list(records(frames, clocks, control=control))
    if not clocks:
        raise ValueError('no clock samples')
    if not control and not any(r['merged'] for r in rows):
        raise ValueError('no active merges')
    bins = list(timeline(gaps, clocks, rows, *times[2:]))
    yield f"control={control} ordinary={len(rows)} merged={sum(r['merged'] for r in rows)}"
    yield 'leg2_s MHz slow n draws passes merged GPU_ms GPU3_ms CPU_ms issue_interval_ms'
    for b in bins:
        yield ('{t:+.2f} {low:g}-{high:g} {slow} {n} {draws:.0f} {passes:.0f} '
               '{merged:.1f} {gpu:.2f} {gpu3:.2f} {cpu:.2f} {interval:.2f}').format(**b)
    yield from core_windows(sensors, clocks, times[2]-SECOND, times[3]+SECOND)
    yield from core_windows(sensors, clocks, gaps[0][0], gaps[-1][1], gaps)
    yield f"min_MHz={min(b['low'] for b in bins):g} over50={sum(b['slow'] for b in bins)}"


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('sensors', type=Path)
    parser.add_argument('--control', action='store_true')
    parser.add_argument('--missing-serial', type=int)
    args = parser.parse_args()
    print(*report(args.folder, args.sensors, args.control, args.missing_serial), sep='\n')
