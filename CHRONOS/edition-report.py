"""Compare genuine private masters and two lyric receipts without publishing their text."""
import json
from pathlib import Path
from common import atomic,sha
def inspect(name):
    job=Path(Path('private',name+'-job.log').read_text().strip())
    source=json.loads(Path('private/edition-input',name+'.json').read_text())
    d=json.loads((job/'draft.json').read_text());proposal=json.loads((job/'proposals.json').read_text())['rows']
    if d['provenance']['recording_sha256']!=source['recording_sha']:raise ValueError('edition mismatch')
    i=0;out=[]
    for n,line in enumerate(d['lines'],1):
        w=line['words'];a=[v['observation'] for v in w if v['observation']]
        subset=proposal[i:i+len(w)];i+=len(w)
        out.append(dict(line=n,words=len(w),accepted=len(a),complete=len(a)==len(w),
                        lexical=sum(bool(v and v['lexical']) for v in subset),
                        acoustic=sum(bool(v and v['acoustic']) for v in subset),
                        supported_start=a[0]['start'] if a and w[0]['observation'] else None,
                        supported_end=a[-1]['end'] if a and w[-1]['observation'] else None))
    return dict(source=source,job=job.name,clean_output_sha=sha(job/'draft.json'),lines=out,
                accepted=sum(x['accepted'] for x in out),words=sum(x['words'] for x in out),
                complete_lines=sum(x['complete'] for x in out),final_four_accepted=sum(x['accepted'] for x in out[-4:]),
                final_four_total=sum(x['words'] for x in out[-4:]))
if __name__=='__main__':
    atomic(Path('results/marley-editions.json'),{k:inspect(k) for k in ['short','long']})
