"""Cross-check all declared extensions after their final predictions, before deleting temporary audio."""
import collections,json
from pathlib import Path
from common import atomic,sha

def read(path):return json.loads(Path(path).read_text())
def check(ok,text):
    if not ok:raise ValueError(text)
def main():
    first=read('protocol.json')['final'];second=list(read('second-cohort.json')['new_validation'])
    third=list(read('joint-design.json')['new_validation']);fourth=list(read('phrase-design.json')['new_validation'])
    expected=set();root=Path('results')
    def receipt(name):
        file=root/(name+'.json');r=read(file)
        check(bool(r),'empty '+str(file));expected.add(file);return r
    def measures(rows):
        for r in rows:
            check(0<=r['at100']<=r['at300']<=r['at500']<=r['at1000']<=r['aligned']<=r['total'],str(r.get('case'))+' denominator')
            check(r['aligned']+r['unlocated']==r['total'],'word denominator')
    for n in first+second:
        measures(receipt('qualification/'+n));measures(receipt('verifier/'+n))
    for n in third:
        measures(receipt('joint-'+n));measures(receipt('separator-'+n))
    for n in ['embers','hila','crowd','seculaire']+third:
        measures(receipt('clock-'+n))
        rr=receipt('free-'+n);check(len(rr)==2,'free path missing')
        for r in rr:check(r['at100']<=r['at300']<=r['at500']<=r['at1000']<=min(r['reference_words'],r['emitted']),'free unit count')
    for n,hits,total in [('crowd',518,521),('seculaire',338,345)]:
        r=next(v for v in receipt('clock-'+n) if v['method']=='speech')
        check((r['at300'],r['total'])==(hits,total),'historical speech regression '+n)
    for n in fourth:measures(receipt('phrases-'+n))
    phones=receipt('manual-phones');check(len(phones)==4,'two phone methods and two recordings');measures(phones)
    for n in read('hfa-design.json')['development']+read('hfa-design.json')['phone_diagnostic']:
        measures(receipt('hfa-'+n))
    for n in read('hfa-local-design.json')['fit']:
        measures(receipt('hfa-local-'+n));measures(receipt('hfa-negatives-'+n))
    for proto,prefix in [('hfa-selection','hfa-'),('hfa-local-selection','hfa-local-')]:
        if receipt(proto)['eligible']:
            for n in read('hfa-design.json')['transfer']:measures(receipt(prefix+n))
    ranking=receipt('source-ranking')
    check(len(ranking)==12*len(first) and all(r['decision'] in ('correct','abstain','false') for r in ranking),'source review cohort')
    pair=receipt('corroboration')
    check(len(pair)==2*12*(len(first)+len(second)),'paired evidence cohort');measures(pair)
    measures(receipt('corroboration-sealed'));measures(receipt('sealed'))
    fake_lines=receipt('negative-line-exports')
    check(len(fake_lines)==3*4*(len(first)+len(second)),'whole false-line cohort')
    for r in fake_lines:
        check(0<=r['artificial_lines_emitted']<=r['artificial_lines']<=2,'natural negative-line layout')
        check(0<=r['artificial_words_retained']<=r['artificial_words'],'negative word count')
    bands=receipt('confidence-bands')
    for label,names in [('A-final',first),('B-transfert',second)]:
        expected=sum(next(x['total'] for x in read(root/'qualification'/(n+'.json'))
                       if x['control']=='clean' and x['method']=='supported') for n in names)
        check(sum(r['real_words'] for r in bands if r['cohort']==label)==expected,'confidence total '+label)
    completion=receipt('cohort-completion')
    check(all(r['planned']==r['scored'] for r in completion.values()),'unfinished registered cohort')

    for name in ['source-ranking','clock-complementarity','repeatability','ends-pooled','player-compatibility','resources-summary',
                 'cohort-summary','processing-typical','model-extensions','targets','local-audit','verification']:receipt(name)
    check(read('protocol.json')['publication'] is False,'publication policy changed')
    audit=read(root/'local-audit.json')
    check(not audit['failed_identities'],'changed recording')
    for name in ('README','RESEARCH','EXPERIMENTS','BENCHMARKS','FAILURES','ARCHITECTURE','INTEGRATION_PLAN'):
        check(Path(name+'.md').stat().st_size>100,'missing '+name)
    atomic(root/'extension-verification.json',dict(validated_tables=len(expected),review_pairs=len(ranking),
          negative_rows_after_dual_support=len([r for r in pair if r['control']!='clean']),
          registered_sets={'A':len(first),'B':len(second),'C':len(third),'P':len(fourth),'sealed':2},
          files={str(p):sha(p) for p in sorted(expected)}))
if __name__=='__main__':main()
