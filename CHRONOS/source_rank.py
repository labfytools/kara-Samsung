"""Compare two verified source hypotheses for one recording, without resolving any absent word."""
import argparse
import json
from pathlib import Path
from _kara_words import words
from common import atomic,sha
from source_review import load

def prefer(left,right):
    def normalize(lines):
        return [(i,tuple(words(w['text'])),w['observation']) for i,line in enumerate(lines) for w in line['words']]
    a,b=map(normalize,(left,right))
    def count(rows,other):
        shared={key for _,key,_ in other}
        exclusive={key for _,key,_ in rows if key and key not in shared}
        supported=[(line,key) for line,key,r in rows if key in exclusive and r and r.get('lexical') and r.get('acoustic')]
        return dict(exclusive_forms=len(exclusive),supported_forms=len({key for _,key in supported}),
                    supported_lines=len({line for line,_ in supported}))
    x,y=count(a,b),count(b,a)
    def qualifies(winner,other):
        return winner['supported_forms']>=3 and winner['supported_lines']>=2 and winner['supported_forms']>=4*other['supported_forms']
    side='left' if qualifies(x,y) else 'right' if qualifies(y,x) else 'undetermined'
    return dict(left=x,right=y,preferred_for_review=side)

def cli():
    p=argparse.ArgumentParser();p.add_argument('left',type=Path);p.add_argument('right',type=Path)
    p.add_argument('--left-text',type=Path);p.add_argument('--right-text',type=Path)
    opts=p.parse_args();left=load(opts.left,opts.left_text);right=load(opts.right,opts.right_text)
    a,b=left['provenance'],right['provenance']
    if a['recording_sha256']!=b['recording_sha256'] or a['policy_sha256']!=b['policy_sha256'] or a['policy_sha256']!=sha('protocol.json'):
        raise ValueError('same recording and reviewed A policy required')
    print(json.dumps(dict(recording=a['recording_sha256'],sources=[a['lyrics_sha256'],b['lyrics_sha256']],
        policy=sha('source-rank-design.json'),**prefer(left['lines'],right['lines'])),ensure_ascii=False))
if __name__=='__main__':cli()
