import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from route_placement import placement, bracket
from dock_colour import WIDTH, HEIGHT, align, stats


class Placement(unittest.TestCase):
    def test_samples(self):
        with TemporaryDirectory() as d:
            folder = Path(d)
            (folder/'command.txt').write_text('1 6 200\n1.25 7 220\n')
            self.assertEqual(placement(folder,0)[0][2], 'unknown')
            masks = folder/'allowed.txt'
            masks.write_text('1 0-7\n1.25 0-7\n')
            self.assertEqual(placement(folder,0)[0][2], '0-7')
            for bad in ['1 0-7\n','1 0-7\n1 0-7\n','1 0-7\n1.25 0-7\n2 0-7\n']:
                masks.write_text(bad)
                with self.assertRaises(ValueError):
                    placement(folder,0)

    def test_brackets(self):
        samples = [(i*100000000, c, '0-7', i) for i,c in enumerate((1,2,6,7))]
        self.assertEqual(bracket(samples,0,50),'0-5')
        self.assertEqual(bracket(samples,100000000,100000050),'transition')
        self.assertEqual(bracket(samples,200000000,200000050),'6-7')
        self.assertEqual(bracket(samples,10,110000000),'unknown')
        self.assertEqual(bracket(samples,-1,1),'unknown')
        self.assertEqual(bracket(samples,400000000,500000000),'unknown')


class DockColour(unittest.TestCase):
    def test_camera_shift_and_brightness(self):
        import random
        ref = random.Random(6).choices(range(200),k=WIDTH*HEIGHT)
        shift = 2*WIDTH-5
        current = [x+20 for x in ref[-shift:]+ref[:-shift]]
        box = (150,80,30,18)
        self.assertEqual(align(ref,current,box),(-5,2,0))
        pixels = [(x,x,0) for x in current]
        actual = stats(pixels,box,-5,2)
        expected = stats([(x,x,0) for x in ref],box,0,0)
        self.assertAlmostEqual(actual[0]-expected[0],20)
        self.assertEqual(actual[2],0)

    def test_lamp_isolated_from_red_specks(self):
        from dock_lamp import measure
        red={(x,y):(200,11,4) for x in range(2,42) for y in range(5,11)}
        red[(70,20)]=(255,1,1)
        self.assertEqual(measure(red,80,30),(240,0,(200,11,4),0))
        red[(1,5)]=red[(0,5)]=(199,12,4)
        with self.assertRaises(ValueError):
            measure(red,80,30)
        with self.assertRaises(ValueError):
            measure({},80,30)
