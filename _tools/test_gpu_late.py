import unittest
from gpu_late import counters, records, window
from test_route_memory import path

ZERO = '0,0,0,0,0,0,0,0,0,0'
BOTH = '2,0,1,2,1,0,0,0,2,8192'
HIT = '2,1,0,1,0,0,1,1,1,4096'


def fixture(enabled=False):
    frames = path('base')
    lines = []
    for f in frames:
        for r in f:
            mode = r['frame']//31 % 2
            r.update(depth8Plan=3, zPlan=3, depth8On=1, zOn=1, indexMode=mode,
                     rgbaMode=1, rgba=4, privateBytes=0)
            if enabled and mode:
                r.update(direct=1, privateBytes=128)
            lines.append(f'late={r["serial"]} {HIT if r["direct"] else BOTH} {ZERO} {ZERO}')
    return frames, '\n'.join(lines)


class Late(unittest.TestCase):
    def test_no_copy_no_claim(self):
        frames, log = fixture()
        rows = list(records(frames, log, []))
        self.assertEqual(rows[0]['groups'][0]['both'], 3)
        self.assertIn('timing suppressed', list(window('dock', rows))[-1])

    def test_private_copy(self):
        frames, log = fixture(True)
        rows = list(records(frames, log, []))
        self.assertTrue(any(row['direct'] == 3 for row in rows))
        with self.assertRaisesRegex(ValueError, 'unaccounted'):
            list(records(frames, '', []))

    def test_control_integrity(self):
        for key, value in [('indexMode', 1), ('zOn', 0), ('rgbaMode', 0), ('privateBytes', 4)]:
            frames, log = fixture()
            frames[3][0][key] = value
            with self.assertRaises(ValueError):
                list(records(frames, log, []))

    def test_malformed_counts(self):
        for triple in ('2,0,1,1,2,0,0,0,0,4096', '2,0,1,1,0,0,1,0,0,4096',
                       '1,0,0,0,0,0,0,0,0,4096', '2,3', '2,0,1,1,0,0,0,1,0,4096'):
            with self.assertRaises(ValueError):
                counters(f'late=1 {triple} {ZERO} {ZERO}')
        with self.assertRaises(ValueError):
            counters(f'late=1 {BOTH} {ZERO} {ZERO}\n'*2)
