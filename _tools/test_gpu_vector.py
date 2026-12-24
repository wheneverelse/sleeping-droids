import unittest
from gpu_vector import records, window
from test_gpu_merge import fixture


def tiled(x,y,pitch):
    major = ((x>>5)+(y>>5)*pitch)<<9
    minor = ((x&7)+((y&14)<<2))<<2
    off = major + ((minor & ~15)<<1) + (minor&15) + ((y&1)<<4)
    return ((off & ~511)<<3 | (y&16)<<7 | (off&448)<<2 |
            ((((y&8)>>2)+(x>>3))&3)<<6 | (off&63))>>2


class Vector(unittest.TestCase):
    def test_address_coverage(self):
        for w,h in ((960,960),(600,352),(1200,352),(1200,704)):
            pitch = (w+31)//32
            seen = bytearray(pitch*32*h//4)
            for y in range((h//32)*32):
                for x in range(0,(w//8)*8,4):
                    offset = tiled(x,y,pitch)
                    if offset%4 or seen[offset//4]:
                        self.fail('misaligned or overlapping vector')
                    seen[offset//4] = 1
                    for lane in (1,2,3):
                        if tiled(x+lane,y,pitch) != offset+lane:
                            self.fail('non-contiguous scalar address')
            self.assertEqual(sum(seen)*4,w*h)

    def test_guest_order(self):
        for width,height in ((600,352),(960,960),(1200,352),(1200,704)):
            pitch=(width+31)//32
            seen=set()
            for group in range(width//8):
                tile,band=divmod(group,4)
                for lane in range(64):
                    if tile>=width//32:
                        x,y=group*8+(lane%2)*4,lane//2
                    else:
                        x=tile*32+(((lane>>2)+2*band)&3)*8+((lane&2)<<1)
                        y=band*8+(lane>>4)*2+(lane&1)
                        for row in range(height//32):
                            self.assertEqual(tiled(x,y+32*row,pitch)//4,
                                             (row*pitch+tile)*256+band*64+lane)
                    seen.add((x,y))
            self.assertEqual(seen,{(x,y) for x in range(0,width,4) for y in range(32)})

    def test_guest_order_fallback(self):
        frames=fixture(False)
        for n,f in enumerate(frames):
            for r in f:
                r.update(vectorMode=7 if n//31%2 else 3,vectorColor=4,vectorDepth=2,
                         linearStores=6 if n//31%2 else 0)
        self.assertTrue(list(records(frames,[],6)))
        frames[33][0]['linearStores']=4
        with self.assertRaises(ValueError):
            list(records(frames,[],6))

    def test_paths(self):
        for mode in (1,2,3,4,5):
            frames = fixture(False)
            for n,f in enumerate(frames):
                base,trial={4:(1,3),5:(2,3)}.get(mode,(0,mode))
                active = trial if n//31%2 else base
                for r in f:
                    r.update(vectorMode=active,vectorColor=4 if active&1 else 0,
                             vectorDepth=2 if active&2 else 0)
            rows = list(records(frames,[],mode))
            self.assertTrue(any(r['vectorDepth']+r['vectorColor'] for r in rows))
            self.assertIn('dock ordinary=',next(window('dock',rows)))
            self.assertTrue(all(bool(r['testedStores'])==bool(r['block']%2) for r in rows))
            frames[33][0]['vectorDepth'] = 1
            with self.assertRaises(ValueError):
                list(records(frames,[],mode))

    def test_matched_direction_and_equal_work(self):
        rows = []
        for i in range(80):
            trial = i//20 % 2
            rows.append(dict(frame=i,block=i//20,draws=(10,10,10),mhz=1050,
                             passes1=2,passes2=2,passes3=2,passes=6,
                             rgba=16,zWrites=8,vectorColor=16*trial,vectorDepth=0,
                             gpu=26-trial,gpu1=3,gpu2=4,gpu3=19-trial,
                             cpu=23,interval=33))
        lines = list(window('dock',rows))
        self.assertTrue(any('meanGPU=-1.000' in line and 'gpu3=-1.000' in line
                            for line in lines))
        for r in rows:
            if r['vectorColor']:
                r['rgba'] += 1
        self.assertIn('active=0 insufficient',list(window('dock',rows))[-1])
