"""Distinguish actual independent inference from a completed job reread."""
import collections,json,sys
from pathlib import Path
import numpy as np
from common import atomic,sha
from lexical import observed
def main():
    def load(p):return json.loads(p.read_text())
    groups={}
    for root in ('umx','stems'):
        collected=collections.defaultdict(list)
        for p in Path('private',root).glob('*/stem.json'):
            i=load(p)['identity']
            mode='ft' if p.parent.name.endswith('-ft') else 'base'
            collected[i[0],mode].append(i[-1])
        repeated=[hs for hs in collected.values() if len(hs)>1]
        groups[root]=dict(repeated_recordings=len(repeated),independent_stems=sum(len(hs) for hs in repeated),
                          groups_with_different_pcm=sum(len(set(hs))>1 for hs in repeated))
    primary='hila';repeat='rep-hila'
    matrices=[np.load(Path('private/huang-cache')/(n+'-umx.npy')) for n in (primary,repeat)]
    sub=[load(Path('private/multilingual')/(n+'-umx')/'clean.json')['rows'] for n in (primary,repeat)]
    asr=[load(Path('private/asr')/(n+'-turbo.json')) for n in (primary,repeat)]
    a,b=[observed(h) for h in asr]
    result=dict(recording='hila',source=asr[0]['source'],same_source=asr[0]['source']==asr[1]['source'],
        emission_shape=list(matrices[0].shape),maximum_absolute_emission_delta=float(np.max(np.abs(matrices[0]-matrices[1]))),
        identical_word_rows=sub[0]==sub[1],annotated_input_units=len(sub[0]),identical_free_transcript=[v['text'] for v in asr[0]['raw']]==[v['text'] for v in asr[1]['raw']],
        identical_observed_words=[v[0] for v in a]==[v[0] for v in b],free_word_count=[len(a),len(b)],repeated_stems=groups)
    if result['identical_observed_words']:result['max_free_onset_difference_s']=max((abs(x[1]-y[1]) for x,y in zip(a,b)),default=None)
    atomic(Path('results/repeatability.json'),result);print(result,flush=True)
if __name__=='__main__':main()
