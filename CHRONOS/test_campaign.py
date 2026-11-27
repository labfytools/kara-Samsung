"""Public counts must preserve denominators and cannot certify a corrupt draft."""
import unittest
from source_rank import prefer
from verify_campaign import validate_counts

class CampaignTests(unittest.TestCase):
    def setUp(self):
        self.row=dict(total=6,aligned=4,unlocated=2,at100=1,at300=2,at500=3,at1000=4,
            input_refused=2,input_accepted=4,input_words=6,false_accepted=0,fake=0,
            lines=2,line500=1,complete_at500=0,complete_lines=1,disorder=0)
    def test_partial_draft(self):
        self.assertIsNone(validate_counts(self.row))
    def test_impossible_measure(self):
        for delta in (dict(unlocated=0),dict(at300=0),dict(disorder=1),dict(complete_lines=3),dict(false_accepted=1)):
            with self.subTest(delta=delta),self.assertRaises(ValueError):
                validate_counts(dict(self.row,**delta))

class SourceTests(unittest.TestCase):
    @staticmethod
    def lines(*texts):
        return [dict(words=[dict(text=w,observation=dict(lexical=True,acoustic=True)) for w in t.split()]) for t in texts]

    def test_repetition_and_identical_text_are_undetermined(self):
        one=self.lines('Paris nuit');other=self.lines('Paris nuit','Paris nuit')
        self.assertEqual(prefer(one,other)['preferred_for_review'],'undetermined')

    def test_requires_distinct_supported_forms_in_two_lines(self):
        common=self.lines('Paris nuit')
        source=common+self.lines('Soleil rouge','Lumière bleu')
        self.assertEqual(prefer(source,common)['preferred_for_review'],'left')
        self.assertEqual(prefer(common,source)['preferred_for_review'],'right')
        for w in source[-1]['words']:w['observation']=None
        self.assertEqual(prefer(source,common)['preferred_for_review'],'undetermined')

class CorroborationTests(unittest.TestCase):
    def test_time_stays_on_selected_path_and_refusals_propagate(self):
        from corroborate import decision
        a=dict(start=2.,end=2.4,lexical=False,acoustic=True)
        b=dict(start=2.3,end=2.6)
        self.assertIsNone(decision(a,b,'lexical_pair'))
        self.assertIsNone(decision(a,None,'supported_pair'))
        self.assertIsNone(decision(a,dict(b,start=2.301),'supported_pair'))
        self.assertEqual(decision(a,b,'supported_pair')['start'],2.)
