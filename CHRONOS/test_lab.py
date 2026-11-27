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

    def test_target_omission_and_extra_token_are_separate(self):
        d=metrics([None,dict(start=.4,end=.8)],[1,None],[(0.,.1),(.3,.4)],[0])
        self.assertEqual((1,1,1,1),(d['input_refused'],d['missing_from_text'],d['refused_present'],d['false_accepted']))

    def test_tagged_draft_round_trip(self):
        with tempfile.TemporaryDirectory() as t:
            dest=Path(t)/'new'
            export(dest,['Ma voix'],[dict(start=.1,end=.2),dict(start=.3,end=.4)],{'tags':{'artist':'Artiste','album':'Album','title':'Chant'}})
            text=(dest/'words.draft.lrc').read_text()
            self.assertIn('[ar:Artiste]',text)
            self.assertEqual(validate(text,True),[(.1,'Ma voix')])

    def test_line_gold_is_independent_of_missing_word_gold(self):
        result=metrics([dict(start=2.,end=2.2),None],[0,1],[(float('nan'),float('nan')),(3.,3.1)],{0:2.1})
        self.assertEqual((1,0,1,1),(result['total'],result['aligned'],result['lines'],result['line500']))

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



class PolicyTests(unittest.TestCase):
    def test_padding_is_not_a_new_word_time(self):
        from lexical import observed
        receipt=dict(complete=True,raw=[dict(start=10,end=12)],wire=[[
            'segment 0 3000 0.0','token 100 .9 2068656c6c6f 10','token 2500 .99 206c617465 11']])
        seen=observed(receipt)
        self.assertEqual([(w,t) for w,t,p in seen],[('hello',11.)])

    def test_unverified_acoustic_ranking(self):
        from policy import decide
        row=dict(start=1.,end=1.25,phones=[['m',1.]],margin=-4.)
        result=decide([['ma']], [row],None,[],{'umx':[dict(impostor=2.)]})
        self.assertFalse(result[0]['lexical'] or result[0]['acoustic'])
        self.assertEqual(result[0]['source'],'umx')

if __name__=='__main__':unittest.main()
