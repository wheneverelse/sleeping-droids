"""I-083. Compare stationary dock material patches against scalar runs."""
import argparse
from pathlib import Path
from statistics import mean, median
import subprocess
from dock_lamp import lamp

WIDTH, HEIGHT = 320, 180
# Anchor is the I-078 dock view, cropped below both overlays.
PATCHES = {
    'teal bin': (194,73,34,41),
    'fish crate': (235,99,68,41),
    'paving': (91,126,44,35),
    'bright table': (207,148,39,22),
}


def read(path):
    raw = subprocess.check_output(['ffmpeg','-loglevel','error','-i',str(path),
                                   '-vf',f'scale={WIDTH}:{HEIGHT}','-pix_fmt','rgb24',
                                   '-frames:v','1','-f','rawvideo','-'])
    if len(raw)!=WIDTH*HEIGHT*3:
        raise ValueError('invalid dock image')
    pixels = list(zip(raw[::3],raw[1::3],raw[2::3]))
    gray = [(54*r+183*g+19*b)>>8 for r,g,b in pixels]
    return pixels,gray


def align(ref, gray, box):
    # Match local luminance gradients, leaving the measured RGB values out
    # of the scoring function. Limit camera motion and never wrap rows.
    x,y,w,h = box
    points = [j*WIDTH+i for j in range(y,y+h-2,3) for i in range(x,x+w-2,3)]
    def gradient(a,i):
        return a[i+2]-a[i],a[i+2*WIDTH]-a[i]
    template = [gradient(ref,i) for i in points]
    def score(dx,dy):
        total = 0
        offset = dx+WIDTH*dy
        for i,(a,b) in zip(points,template):
            u,v = gradient(gray,i+offset)
            total += abs(a-u)+abs(b-v)
        return total/(2*len(points)),abs(dx)+abs(dy),dx,dy
    error,_,dx,dy = min(score(dx,dy)
                        for dx in range(max(-16,-x),min(16,WIDTH-x-w)+1)
                        for dy in range(max(-7,-y),min(7,HEIGHT-y-h)+1))
    return dx,dy,error


def stats(pixels,box,dx,dy):
    x,y,w,h = box
    selected = [pixels[j*WIDTH+i] for j in range(y+dy,y+dy+h) for i in range(x+dx,x+dx+w)]
    return tuple(mean(channel) for channel in zip(*selected))


def report(anchor, controls, candidate):
    original = read(anchor)
    frames = [original]+[read(p) for p in controls]+[read(candidate)]
    for name,box in PATCHES.items():
        values = []
        for pixels,gray in frames:
            dx,dy,err = align(original[1],gray,box)
            values.append((stats(pixels,box,dx,dy),err,dx,dy))
        rgb,err,dx,dy = values[-1]
        base = list(zip(*(r[0] for r in values[:-1])))
        centre = tuple(round(median(v),1) for v in base)
        outside = tuple(round(max(min(v)-c,c-max(v),0),1) for c,v in zip(rgb,base))
        yield (f'{name} scalar_median={centre} candidate={tuple(round(c,1) for c in rgb)} '
               f'outside_range={outside} shift={dx},{dy} gradient_error={err:.1f} '
               f'control_max={max(r[1] for r in values[:-1]):.1f}')
    for path,(pixels,_) in zip([anchor,*controls,candidate],frames,strict=True):
        # Resampling a moving, narrow source changes the apparent highlights.
        try:
            count,angle,rgb,peak = lamp(path)
        except ValueError as error:
            yield f'{path.parent.name}/{path.name} lamp unavailable ({error})'
        else:
            yield (f'{path.parent.name}/{path.name} lamp pixels={count} angle={angle:.1f} '
                   f'median={rgb} red255={peak:.1f}%')
        world = pixels[50*WIDTH:]
        yield f'near_white={100*sum(min(c)>=250 for c in world)/len(world):.3f}%'


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('anchor',type=Path)
    p.add_argument('candidate',type=Path)
    p.add_argument('controls',nargs='+',type=Path)
    args = p.parse_args()
    print(*report(args.anchor,args.controls,args.candidate),sep='\n')
