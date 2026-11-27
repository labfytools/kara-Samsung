"""Export complete supported lines as create-only experimental drafts."""
import json, math, os, re, sys
from pathlib import Path
from _paroles_lrc import parse_lrc, MAX_LRC_BYTES, STAMP, WORD_STAMP

def stamp(t):
    cs=math.floor(t*100+.5)
    return f'{cs//6000:02d}:{cs//100%60:02d}.{cs%100:02d}'

def validate(text,enhanced):
    if len(text.encode())>MAX_LRC_BYTES:raise ValueError('Kara LRC byte limit')
    previous=-1.;headers=set()
    for row in text.splitlines():
        header=re.fullmatch(r'\[(ar|ti|al|offset):([^\[\]<>\r\n]+)\]',row)
        if header:
            key,value=header.groups()
            if previous>=0 or key in headers or (key=='offset' and value!='0'):raise ValueError('metadata')
            headers.add(key);continue
        start=STAMP.match(row)
        if not start:raise ValueError('line timestamp')
        def seconds(value):
            # Both supported separators have identical millisecond semantics
            # in Kara. Apply its grammar to line and word delimiters alike.
            m,s,frac=STAMP.fullmatch('['+value[1:-1]+']').groups()
            return int(m)*60+int(s)+int((frac or '').ljust(3,'0'))/1000
        t=seconds(start[0])
        if t<=previous:raise ValueError('time order')
        words=row[start.end():]
        stamps=list(WORD_STAMP.finditer(words))
        if enhanced:
            if not stamps or stamps[0].start()!=0 or seconds(stamps[0][0])!=t:raise ValueError('first word')
            times=[seconds(m[0]) for m in stamps]
            if any(b<=a for a,b in zip(times,times[1:])):raise ValueError('word order')
            segments=WORD_STAMP.split(words)[1:]
            if any(len(s.split())!=1 for s in segments):raise ValueError('word missing timestamp')
            previous=times[-1]
        else:
            if stamps or not words.strip():raise ValueError('line text')
            previous=t
        if any(c in WORD_STAMP.sub('',words) for c in '[]<>'):raise ValueError('markup')
    return parse_lrc(text)

def export(out,lines,observations,provenance):
    if sum(len(line.split()) for line in lines)!=len(observations):raise ValueError('text mismatch')
    last=-1.;pos=0;standard=[]
    for tag,key in [('ar','artist'),('ti','title'),('al','album')]:
        value=provenance.get('tags',{}).get(key)
        if value and len(value)<=250 and not any(c in value for c in '[]<>\r\n'):
            standard.append(f'[{tag}:{value}]')
    standard.append('[offset:0]')
    enhanced=standard.copy();headers=len(standard);entries=[]
    for line in lines:
        words=line.split();part=observations[pos:pos+len(words)];pos+=len(words)
        if not words or any(c in line for c in '[]<>\r\n'):raise ValueError('unsupported lyric markup')
        for obs in part:
            if obs is None:continue
            t,e=obs['start'],obs['end']
            if not all(math.isfinite(x) for x in (t,e)) or not 0<=t<e<600 or t<last-1e-7:
                raise ValueError('invalid observation')
            last=e
        entries.append(dict(text=line,words=[dict(text=w,observation=v) for w,v in zip(words,part)]))
        if any(v is None for v in part):continue
        start='['+stamp(part[0]['start'])+']'
        standard.append(start+line)
        enhanced.append(start+' '.join('<'+stamp(v['start'])+'>'+w for w,v in zip(words,part)))
    plain='\n'.join(standard)+'\n';rich='\n'.join(enhanced)+'\n'
    if validate(plain,False)!=validate(rich,True):raise ValueError('Kara round trip')
    out.mkdir(mode=0o700,parents=False,exist_ok=False)
    if len(standard)>headers:
        (out/'lines.draft.lrc').write_text(plain)
        (out/'words.draft.lrc').write_text(rich)
    # A manifest is published last. Null preserves the original token and
    # expresses abstention without inventing acoustic evidence.
    from common import atomic
    atomic(out/'draft.json',dict(status='experimental',provenance=provenance,lines=entries))
if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser(description='Valider un brouillon LRC CHRONOS et le relire avec le parseur Kara.')
    ap.add_argument('file',type=Path);ap.add_argument('format',choices=('standard','enhanced'))
    opts=ap.parse_args()
    parsed=validate(opts.file.read_text(encoding='utf-8-sig'),opts.format=='enhanced')
    if not parsed:raise SystemExit('Aucune ligne synchronisée dans le fichier.')
    print(len(parsed),'lignes synchronisées')
