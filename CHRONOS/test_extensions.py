import unittest
from pathlib import Path
import numpy as np
from edition_pieces import local_time
from endtime import extend
from verifier_study import decisions

class EvidenceTests(unittest.TestCase):
    def test_competing_clocks_abstain(self):
        clock=dict(rate=1.,offset=2.,anchors=[[5.,7.]])
        data=dict(pieces=[clock])
        self.assertEqual(local_time(data,5.1),7.1)
        self.assertIsNone(local_time(data,9.0))
        data['pieces'].append(dict(clock,offset=12.))
        self.assertIsNone(local_time(data,5.1))

    def test_vocal_extension_stops_before_reentry(self):
        level=np.full(200,-90.);level[20:81]=-14.;level[93:140]=-13.
        periodic=np.ones_like(level)
        items=[dict(start=.2,end=.48),dict(start=.99,end=1.1)]
        got=extend(items,(level,periodic),9,3)
        self.assertAlmostEqual(got[0]['end'],.81)
        self.assertEqual(got[0]['start'],.2)

    def test_text_probability_alone_cannot_accept(self):
        r=dict(start=1.,end=1.2,phones=[['a',1.]])
        self.assertEqual(decisions([r],[dict(logp=-.1,information=-1.)],-4.,0.),[None])

if __name__=='__main__':unittest.main()
