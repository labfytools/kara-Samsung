import tempfile, unittest
from pathlib import Path
import numpy as np
from lrc import export, validate
from retrieval import chain
from score import metrics

class Tests(unittest.TestCase):
    def test_abstention_denominator(self):
        d=metrics([None,dict(start=1.,end=1.5),dict(start=2.,end=3.)],[0,1,None],[(0.,.5),(1.,1.5)],[0])
        self.assertEqual((2,1,1,1,0),(d['total'],d['at300'],d['unlocated'],d['false_accepted'],d['line500']))

    def test_skip_empty_phrase(self):
        rows=[[(0,1,8),(3,4,0),(5,6,0)],[],[(4,5,9),(8,9,0),(9,10,0)]]
        self.assertEqual(chain(rows,0),[(0,1),None,(4,5)])

    def test_no_invented_times_or_overwrite(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)/'new'
            data=[dict(start=.125,end=.4),dict(start=.45,end=.70),None]
            export(d,['Voix claire','Silence'],data,{'fixture':True})
            rich=(d/'words.draft.lrc').read_text()
            self.assertIn('<00:00.13>Voix <00:00.45>claire',rich)
            self.assertNotIn('Silence',rich)
            with self.assertRaises(FileExistsError):export(d,['Voix claire','Silence'],data,{})
            with self.assertRaises(ValueError):validate('[00:01.00]<00:01.01>Voix',True)
            with self.assertRaises(ValueError):validate('[00:01.00]<00:01.00>Voix claire',True)

if __name__=='__main__':unittest.main()
