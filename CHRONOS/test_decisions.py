import unittest
import numpy as np
from adaptive_clock import route
from candidate_evidence import teacher_decisions
from free_path import group,lexical_pairs
from free_study import count_pairs
from joint_verifier import features,fit,predict

class ConditionalEvidenceTests(unittest.TestCase):
    def test_missing_evidence_keeps_the_original_slot(self):
        row=dict(start=1.,end=1.2,phones=[['a',1.]])
        p=dict(logp=-1.,information=1.5)
        proposed,visible=teacher_decisions([row,None,row],[p,p,None],dict(logp=-2.,information=1.))
        self.assertEqual([bool(r) for r in proposed],[True,False,True])
        self.assertEqual([bool(r) for r in visible],[True,False,False])
        self.assertEqual(visible[0]['teacher'],p)

    def test_classifier_ignores_text_and_preserves_unknown(self):
        r=dict(start=1.,end=1.2,phones=[['a',1.]],margin=-1.,min_margin=-2.)
        p=dict(logp=-2.,information=3.,minimum=-2.)
        x,ok=features([r,r],[p,None])
        self.assertEqual(list(ok),[True,False])
        m=fit([(x[:1],1),(x[1:],0)])
        self.assertEqual(predict([r,r],[p,None],m)[1],None)
        self.assertTrue(np.allclose(features([dict(r,text='opaque'),r],[p,None])[0],x))

    def test_temporal_tolerance_is_one_to_one(self):
        t=[(('same',),2.),(('same',),2.3)]
        self.assertEqual(count_pairs(t,[(('same',),2.15)],.3),1)
        self.assertEqual(count_pairs(t,[(('other',),2.15)],1),0)

    def test_repeated_free_word_requires_a_unique_partner(self):
        self.assertEqual(lexical_pairs([('a',1.,.9),('a',1.3,.9)],[('a',1.2,.9)]),[])
        self.assertEqual(lexical_pairs([('cat',1.,.9)],[('cat',1.6,.99)]),[])
        self.assertEqual(len(lexical_pairs([('cat',1.,.9)],[('cat',1.3,.99)])),1)
        a=dict(start=1.,end=1.2,i=0,j=0)
        self.assertEqual(group([a,dict(a,start=1.3,i=2,j=1)]),[])

    def test_clock_switch_preserves_time_order(self):
        def line(a,b):return dict(start=a,end=b,phones=[['a',a]])
        speech=[dict(start=1.,end=2.,phone_margins=[0.]),dict(start=2.1,end=3.,phone_margins=[-10.])]
        singing=[line(.1,.5),line(1.5,1.9)]
        rr=route([1,1],singing,speech,.5)
        self.assertLessEqual(rr[0]['end'],rr[1]['start'])
        self.assertEqual(len(rr),2)
if __name__=='__main__':unittest.main()
