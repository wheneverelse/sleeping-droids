import unittest
from opening_jitter import pairs


class OpeningJitter(unittest.TestCase):
    def test_adjacent_matching(self):
        frames = [[dict(frame=n, serial=3*n+j, draws=15, issue=100*n+10*j,
                        issueCpu=50*n+5*j, replayNs=1, replayCpu=1, submitNs=1,
                        submitCpu=1, ns=4, zOn=0) for j in range(3)] for n in range(10)]
        def count():
            return len(list(pairs(frames,0,1000)))
        self.assertEqual(count(),2)
        frames[3][-1]['zOn'] = 1
        self.assertEqual(count(),1)
        frames[9][0]['draws'] += 11
        self.assertEqual(count(),0)
        frames[9][0]['draws'] -= 1
        self.assertEqual(count(),1)
        frames[8][0]['serial'] += 1
        self.assertEqual(count(),0)

    def test_wait_cpu_and_cumulative_queue(self):
        from opening_jitter import waits
        row = dict(ringNs=80,ringCpu=30,regNs=0,regCpu=0,fenceNs=25,fenceCpu=20,
                   schedOk=1,queuedNs=800)
        self.assertEqual(waits(dict(row,queuedNs=550),row),
                         dict(ring=50,reg=0,fence=5,queued=250))
        self.assertNotIn('queued',waits(dict(row,schedOk=0),row))
        with self.assertRaises(ValueError):
            waits(dict(row,queuedNs=801),row)
