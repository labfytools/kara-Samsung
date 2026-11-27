"""Quantify complementary clock errors; any choice using reference time is marked oracle."""
import json
import math
from pathlib import Path
from evidence import write_table
from preliminary import gold

def main(names):
    out=[]
    for name in names:
        f=Path('private/clock-decisions')/(name+'.json')
        tiers=json.loads(f.read_text())['tiers'];truth,lines=gold(name)
        def hits(rows):
            return [int(bool(r and math.isfinite(t) and abs(r['start']-t)<=.30000000001)) for r,(t,_) in zip(rows,truth,strict=True)]
        a,b=hits(tiers['singing']),hits(tiers['speech'])
        edges=[*lines,len(truth)]
        best=sum(max(sum(a[i:j]),sum(b[i:j])) for i,j in zip(edges,edges[1:]))
        out.append(dict(case=name,annotated=sum(math.isfinite(t) for t,e in truth),speech_at300=sum(b),singing_at300=sum(a),
                  only_singing=sum(x and not y for x,y in zip(a,b)),only_speech=sum(y and not x for x,y in zip(a,b)),
                  both=sum(x and y for x,y in zip(a,b)),neither=sum(math.isfinite(t) and not x and not y for x,y,(t,e) in zip(a,b,truth)),
                  oracle_line_at300=best,oracle_word_at300=sum(x or y for x,y in zip(a,b)),automatic_adaptive_at300=sum(hits(tiers['adaptive'])) if 'adaptive' in tiers else None))
    write_table('clock-complementarity',out)
if __name__=='__main__':
    import sys
    main(sys.argv[1:])
