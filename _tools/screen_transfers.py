"""I-068. Check the change in dispatch mix separately from ordinary-frame timing."""
import argparse
from collections import Counter
from pathlib import Path

from gpu_edges import tags
from gpu_matrix import verified_frames
from harbour_frames import latency_rows
from route_pair import validate


def dispatches(row, span):
    if len(span)!=20 or span[0]!=row['ns'] or sum(span[6::2])!=span[4] or min(span)<0:
        raise ValueError('invalid final counters')
    mode=row['screenMode']
    if (mode not in (0,1) or row['screenWrites']!=mode or row['displayLoads']!=1
            or row['displayMode']!=1):
        raise ValueError('inconsistent final display path')
    return tuple(span[i] for i in (6,7,12,13,18,19))


def describe(frames, log):
    spans,_=tags(log)
    counts=[Counter(),Counter()]
    for frame in frames:
        r=frame[-1]
        if len(frame)!=3 or r['draws']<2000 or r['frame']%5:
            continue
        samples=spans.get(r['serial'],[])
        if not samples:
            raise ValueError('missing final submission counters')
        key=dispatches(r,samples[-1])
        counts[r['screenMode']][key]+=1
    if not all(counts):
        raise ValueError('missing comparison')
    yield 'Resolve calls/groups, dump calls/groups, other calls/groups'
    for mode,values in enumerate(counts):
        yield f'mode={mode} sampled={sum(values.values())} common={values.most_common(4)}'
    # 64x8 reference vs 8x8 direct, and a 7200-group dump. Report
    # occurrence of the corresponding shape, never infer a time saving.
    delta=(0,12600,-1,-7200,0,0)
    for key,n in counts[0].most_common():
        changed=tuple(a+b for a,b in zip(key,delta))
        if counts[1][changed]:
            yield f'{key} ({n}) -> {changed} ({counts[1][changed]})'


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('sensors',type=Path)
    parser.add_argument('--missing-serial',type=int)
    args=parser.parse_args()
    gaps=latency_rows((args.folder/'latency.txt').read_text())[0]
    log=(args.folder/'cost.log').read_text()
    frames=verified_frames(log,gaps[0][0],gaps[-1][1],args.missing_serial)
    _,times,_=validate((args.sensors/'selection.log').read_text(),True)
    print(*describe([f for f in frames if f[-1]['issue']<times[0]],log),sep='\n')
