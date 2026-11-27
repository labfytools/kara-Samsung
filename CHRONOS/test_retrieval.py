import unittest
import numpy as np
from phrases import path,retrieve
from source_review import compare,transfer
class RetrievalTests(unittest.TestCase):
    def test_two_identical_phones_require_a_separating_frame(self):
        grid=np.full((5,72),-12.,dtype='f');grid[:,71]=0
        grid[1,4]=grid[3,4]=0
        result=retrieve(grid,[4,4],1)
        self.assertEqual(result[0][:2],(1,4))
        self.assertGreater(result[0][2],-.1)

    def test_global_path_can_skip_or_choose_second_occurrence(self):
        candidates=[[(0,2,-.2)],[(8,11,-.3),(2,4,-.4)],[(5,7,-.3)],[(10,12,-10.)]]
        out=path(candidates,[2]*4,-1.)
        self.assertEqual([x[:2] if x else None for x in out],[(0,2),(2,4),(5,7),None])

    def test_cross_edition_preserves_source_only_line(self):
        def draft(digest,text):
            return dict(provenance=dict(recording_sha256=digest,lyrics_sha256='text'+digest),
                        lines=[dict(text=w,words=[dict(observation=None)]) for w in text])
        a=draft('s',['cue','extra']);b=draft('t',['cue'])
        with self.assertRaises(ValueError):compare(a,b)
        out=compare(a,b,dict(source_sha='s',target_sha='t',mapping=None))
        self.assertEqual(out['lines'][-1]['state'],'only_left_source')
        self.assertEqual(out['action'],'review_only')

    def test_no_extrapolation_beyond_acoustic_center(self):
        m=dict(mapping=dict(target_seconds_per_source_second=1.,offset=1.,source_verified_centers=[3.,12.]),
               anchors=[[3.,4.,.8,.2],[12.,13.,.8,.2]])
        self.assertIsNone(transfer(1.,m));self.assertIsNone(transfer(7.5,m))
        self.assertEqual(transfer(12.,m),13.)
class ExactCtcTests(unittest.TestCase):
    def test_each_terminal_score_matches_its_exact_admissible_window(self):
        import numpy as np
        from phrase_exact import exact
        from phrase_limit_check import kernel
        calc=kernel();random=np.random.default_rng(20261127)
        for limit in (1,3,6,14):
            features=-random.random((43,72),dtype=np.float32)
            labels=np.array([1,2,2],dtype=np.int32)
            actual,starts=exact(features,labels,limit,calc,7)
            expected=[calc(features[max(0,t-limit+1):t+1],labels,limit)[-1] for t in range(len(features))]
            np.testing.assert_array_equal(actual,expected)
            self.assertTrue(all(t-s+1<=limit for t,s in enumerate(starts) if np.isfinite(actual[t])))

if __name__=='__main__':unittest.main()
