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

class ResultPublicationTests(unittest.TestCase):
    def test_two_publishers_leave_matching_table_and_receipt(self):
        import csv,json,os,subprocess,sys,tempfile
        from pathlib import Path
        lab=Path(__file__).resolve().parent
        env=dict(os.environ,PYTHONPATH=os.pathsep.join([str(lab),str(lab.parent/'bin')]),OPENBLAS_NUM_THREADS='1')
        code="from evidence import write_table\nimport sys\nfor i in range(3):write_table('shared',[dict(writer=sys.argv[1],row=j) for j in range(12)])"
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'private').mkdir();(root/'results').mkdir()
            jobs=[subprocess.Popen([sys.executable,'-c',code,str(i)],env=env,cwd=root) for i in range(2)]
            self.assertEqual([p.wait(timeout=20) for p in jobs],[0,0])
            ref=json.loads((root/'results/shared.json').read_text())
            with (root/'results/shared.csv').open() as f:written=list(csv.DictReader(f))
            self.assertEqual([(v['writer'],v['row']) for v in ref],[(v['writer'],int(v['row'])) for v in written])

class EvidenceLabelTests(unittest.TestCase):
    def test_two_independent_flags_and_missing_observation(self):
        from confidence_study import evidence_label
        self.assertEqual(evidence_label(None), 'sans proposition')
        for lexical, acoustic, label in [(False, False, 'aucun'), (False, True, 'phonétique'),
                                         (True, False, 'transcription'), (True, True, 'transcription et phonétique')]:
            with self.subTest(lexical=lexical, acoustic=acoustic):
                self.assertEqual(evidence_label(dict(lexical=lexical, acoustic=acoustic)), label)

class ArtificialLinesTests(unittest.TestCase):
    def test_extra_section_and_tail_keep_their_two_visible_lines(self):
        from negative_lines import layout
        words=[['first'], ['second','one'], ['three'], ['last']]
        lines, new=layout(words, 'extra_section')
        self.assertEqual(new, {1, 2})
        self.assertEqual([lines[i] for i in sorted(new)], words[:2])
        self.assertEqual(layout(words, 'tail'), (words+words[:2], {4, 5}))

class KaraFractionTests(unittest.TestCase):
    def test_colon_and_decimal_marks_share_karas_fraction_scale(self):
        from lrc import validate
        self.assertEqual(validate('[00:01:04]<00:01.040>Une <00:02:4>note',True),
                         [(1.04, 'Une note')])
        with self.assertRaises(ValueError):
            validate('[00:01:04]<00:01.041>Une',True)
