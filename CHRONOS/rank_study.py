"""Score both directions of a source review; preserve unknown decisions and false endorsements."""
import json
from pathlib import Path
from common import sha
from source_rank import prefer
from evaluate import line_shape
from evidence import write_table

def read(path):return json.loads(Path(path).read_text())
def line_rows(lines,rows):
    start=0;out=[]
    for line in lines:
        section=rows[start:start+len(line)];start+=len(line)
        out.append(dict(words=[dict(text=w,observation=r) for w,r in zip(line,section,strict=True)]))
    if start!=len(rows):raise ValueError('source units')
    return out

def main():
    design=read('source-rank-design.json');out=[]
    for name,other in design['foreign_sources'].items():
        path=Path('private/decisions')/name
        lyrics=Path('private/inputs')/name/'lyrics.txt'
        orig=[s.split() for s in lyrics.read_text().splitlines()]
        clean=read(path/'clean.json');first=line_rows(orig,clean['rows'])
        def score(control,second):
            result=prefer(first,second)
            reverse=prefer(second,first)['preferred_for_review']
            if reverse!={'left':'right','right':'left','undetermined':'undetermined'}[result['preferred_for_review']]:raise ValueError('asymmetric choice')
            out.append(dict(case=name,control=control,policy=sha('source-rank-design.json'),decision={'left':'correct','right':'false','undetermined':'abstain'}[result['preferred_for_review']],
                    original_supported_forms=result['left']['supported_forms'],other_supported_forms=result['right']['supported_forms'],
                    original_supported_lines=result['left']['supported_lines'],other_supported_lines=result['right']['supported_lines']))
        for f in sorted(path.glob('*.json')):
            if f.stem=='clean':continue
            d=read(f);score(f.stem,line_rows(line_shape(orig,d['words'],d['index']),d['rows']))
        f=Path('private/foreign')/(name+'-'+other+'.json');d=read(f)
        text=Path('private/inputs')/other/'lyrics.txt'
        if sha(text)!=d['candidate_sha']:raise ValueError('foreign source identity')
        score('foreign',line_rows([s.split() for s in text.read_text().splitlines()],d['proposals']))
    write_table('source-ranking',out)
if __name__=='__main__':main()
