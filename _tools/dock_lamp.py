"""I-084. Measure the swinging red dock lamp before downsampling."""
import argparse
from math import atan2,degrees
from pathlib import Path
from statistics import mean, median
import subprocess


def component(red):
    remaining = set(red)
    best = []
    while remaining:
        part = [remaining.pop()]
        for x,y in part:
            for point in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                if point in remaining:
                    remaining.remove(point)
                    part.append(point)
        if len(part)>len(best):
            best = part
    return best


def measure(red,width,height):
    part = component(red)
    if len(part)<200 or any(x in (0,width-1) or y in (0,height-1) for x,y in part):
        raise ValueError('lamp too small or clipped by search box')
    cx,cy = (mean(c) for c in zip(*part))
    xy = sum((x-cx)*(y-cy) for x,y in part)
    diff = sum((x-cx)**2-(y-cy)**2 for x,y in part)
    angle = degrees(atan2(2*xy,diff))/2
    pixels = [red[k] for k in part]
    return (len(part), angle, tuple(median(c) for c in zip(*pixels)),
            100*sum(c[0]==255 for c in pixels)/len(part))


def lamp(path):
    with path.open('rb') as source:
        header = source.read(24)
    if header[16:24] != (1920).to_bytes(4,'big')+(1080).to_bytes(4,'big'):
        raise ValueError('expected a 1920 by 1080 dock PNG')
    w,h = 336,168
    raw = subprocess.check_output(['ffmpeg','-loglevel','error','-i',str(path),
            '-vf',f'crop={w}:{h}:948:156','-pix_fmt','rgb24','-frames:v','1','-f','rawvideo','-'])
    if len(raw)!=3*w*h:
        raise ValueError('short image')
    red = {(i%w,i//w):c for i,c in enumerate(zip(raw[::3],raw[1::3],raw[2::3]))
           if c[0]>120 and c[0]>2*max(c[1:])}
    return measure(red,w,h)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('png', type=Path, nargs='+')
    for path in p.parse_args().png:
        n,angle,rgb,peak=lamp(path)
        print(f'{path.parent.name}/{path.name} area={n} angle={angle:.1f} median={rgb} red255={peak:.1f}%')
