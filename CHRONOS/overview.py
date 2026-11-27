"""Compare the registered methods by recording and corruption, preserving split identity."""
import argparse,collections,json,math
from pathlib import Path
from common import sha
from evidence import write_table
from preliminary import gold
from lrc import validate
from draft_cache import example

def read(p):return json.loads(Path(p).read_text())
A=read('protocol.json')['final'];B=list(read('second-cohort.json')['new_validation']);C=list(read('joint-design.json')['new_validation']);P=list(read('phrase-design.json')['new_validation'])
CAT=read('results/catalogue.json')
NEG=['rare','common','near','local_common','local_near','homophone','insert','repeat','tail','extra_section','omit']

def display(case,method,rows,signature):
    text=Path('private/inputs')/case/'lyrics.txt';lines=text.read_text().splitlines()
    provenance=dict(recording=case,method=method,source=signature,text_sha256=sha(text))
    root=Path('private/comparative-examples');root.mkdir(exist_ok=True)
    target=root/(case+'-'+method+'-'+signature[:12])
    example(target,lines,rows,provenance)
    result=[];ref,starts=gold(case);pos=0;indices=[]
    for ix,line in zip(starts,lines,strict=True):
        group=rows[pos:pos+len(line.split())];pos+=len(group)
        if group and all(group):indices.append(ix)
    if (target/'lines.draft.lrc').exists():
        result=validate((target/'lines.draft.lrc').read_text(),False)
        if result!=validate((target/'words.draft.lrc').read_text(),True):raise ValueError('player disagreement')
    if len(result)!=len(indices):raise ValueError('draft cardinality')
    return len(result),sum(abs(t-starts[i])<=.5+1e-8 for i,(t,l) in zip(indices,result))

def main(partial):
    report=[];controls=[];strata=[]
    primary_lrc=read('results/lrc-coverage.json')
    exports={r['case']:(r['exported_lines'],r['exported_lines_at500']) for r in primary_lrc}
    def collect(n,file,cohort,select,source):
        if not file.exists() and partial:return
        data=read(file);table={};grouped=collections.defaultdict(list)
        for row in data:grouped[row['method']].append(row)
        for method in select:
            if method not in grouped:continue
            rs=grouped[method];clean=next(r for r in rs if r['control']=='clean')
            negative=[r for r in rs if r['control']!='clean']
            # Development HILA has a Demucs clean comparator only. It has
            # no adversarial cohort for this raw separator, so keep its timing
            # in the underlying table and omit it from paired comparisons.
            if n=='hila' and method=='demucs_raw' and not negative:continue
            if len(negative)!=11:raise ValueError(str(file)+' incomplete controls')
            meta=CAT.get(n,{'Language':'English','Genre':'non documenté','Title':n})
            common=dict(case=n,language=meta['Language'],genre=meta['Genre'],title=meta['Title'],cohort=cohort,method=method)
            output=(None,None)
            if method=='supported' and n in exports:output=exports[n]
            if method in ('teacher','joint') and source:
                artifact,mode=source
                d=read(artifact);rows=d['rows'] if mode=='teacher' else d['methods'][method]
                output=display(n,method,rows,sha(artifact))
            total=sum(r['fake'] for r in negative);false=sum(r['false_accepted'] for r in negative)
            report.append(dict(**common,**{k:v for k,v in clean.items() if k not in (*common,'split','control')},
                 negative_total=total,negative_accepted=false,negative_rate=round(false/total,5) if total else None,
                 complete_lines=output[0],complete_at500=output[1]))
            for r in negative:controls.append(dict(**common,control=r['control'],**{k:r.get(k) for k in ('fake','false_accepted','missing_from_text','refused_present','neighbor_total','neighbor_at300','artificial_lines','artificial_lines_accepted')}))
    for n in [*A,*B,'embers','hila','crowd','seculaire','musdb1','musdb2']:
        cohort='A-final' if n in A else 'B-comparaison' if n in B else 'MUSDB-externe' if n.startswith('musdb') else 'historique' if n in ('crowd','seculaire') else 'A-développement/réglage'
        collect(n,Path('results/qualification',n+'.json'),cohort,['supported','proposal','umx_raw','demucs_raw','lexical_only'],None)
    for n in [*B,*A,'embers','hila','crowd','seculaire','countryfr','jazzfr']:
        cohort='B-final' if n in B else 'A-transfert' if n in A else 'historique' if n in ('crowd','seculaire') else 'B-développement/réglage'
        collect(n,Path('results/verifier',n+'.json'),cohort,['teacher','forced'],(Path('private/verifier')/n/'clean.json','teacher'))
    for n in C:
        collect(n,Path('results/joint-'+n+'.json'),'C-final',['teacher','joint','forced'],(Path('private/joint-decisions')/n/'clean.json','joint'))
    if Path('phrase-protocol.json').exists():
        chosen=read('phrase-protocol.json')['threshold']
        for n in [*P,'embers','hila','countryfr','jazzfr']:
            collect(n,Path('results/phrases-'+n+'.json'),'P-final' if n in P else 'P-développement/réglage',list(dict.fromkeys(['-20',chosen,'forced'])),None)
    for n in ([] if partial else [*A,*B,*C,*P,'embers','hila','crowd','seculaire']):
        truth,lines=gold(n);usable=[(a,b) for a,b in truth if math.isfinite(a) and math.isfinite(b)]
        meta=CAT[n];span=usable[-1][1]-usable[0][0];gaps=[b[0]-a[1] for a,b in zip(usable,usable[1:])]
        strata.append(dict(case=n,genre=meta['Genre'],language=meta['Language'],annotated_words=len(usable),
            words_per_s_between_first_and_last=round(len(usable)/span,3),largest_internal_unannotated_gap_s=round(max(gaps),3),**{k:meta[k] for k in ('LyricOverlap','Polyphonic','NonLexical')}))
    write_table('comparisons',report);write_table('all-controls',controls);
    if strata:write_table('recording-conditions',strata)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--partial',action='store_true');main(p.parse_args().partial)
