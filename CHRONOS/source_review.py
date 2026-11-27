"""Compare two verified lyric drafts, with local acoustic support for cross-edition transfers."""
import argparse,json
from pathlib import Path
from common import atomic,sha
from _kara_reference import align_words
from _kara_words import words

def load(folder,source=None):
    receipt=json.loads((folder/'complete.json').read_text())
    for name in ('draft.json',):
        if name not in receipt['files'] or sha(folder/name)!=receipt['files'][name]:raise ValueError('incomplete source receipt')
    data=json.loads((folder/'draft.json').read_text())
    raw=folder/'source.txt' if 'source.txt' in receipt['files'] else source
    if raw is None:raise ValueError('historical job requires its original raw text')
    if sha(raw)!=data['provenance']['lyrics_sha256'] or ('source.txt' in receipt['files'] and sha(raw)!=receipt['files']['source.txt']):raise ValueError('source-text identity')
    return data

def transfer(t,mapping):
    if mapping is None:return t
    fit=mapping['mapping']
    if not fit:return None
    rate=fit['target_seconds_per_source_second'];offset=fit['offset']
    a,b=fit['source_verified_centers']
    if not a<=t<=b:return None
    close=any(abs(s-t)<=3.0 and v>=.60 and margin>=.06 and abs(target-rate*s-offset)<=.25
              for s,target,v,margin in mapping['anchors'])
    return rate*t+offset if close else None

def compare(left,right,mapping=None):
    lp=left['provenance'];rp=right['provenance']
    if mapping is None and lp['recording_sha256']!=rp['recording_sha256']:raise ValueError('verified recording map needed')
    if mapping is not None and (mapping['source_sha'],mapping['target_sha'])!=(lp['recording_sha256'],rp['recording_sha256']):raise ValueError('wrong mapping direction or recording')
    ll=left['lines'];rr=right['lines'];a=[tuple(words(l['text'])) for l in ll];b=[tuple(words(l['text'])) for l in rr]
    match,total,ambiguous=align_words(a,b)
    def evidence(line):
        found=[w['observation'] for w in line['words']]
        return dict(words=len(found),supported=sum(v is not None for v in found),complete=bool(found) and all(found),
                    onset=found[0]['start'] if found and found[0] else None)
    result=[]
    for i,line in enumerate(ll):
        le=evidence(line);j=match.get(i)
        if j is None:
            state='occurrence_ambiguous' if a[i] in b else 'only_left_source'
            result.append(dict(left=i,right=None,state=state,left_evidence=le));continue
        re=evidence(rr[j]);mapped=transfer(le['onset'],mapping) if le['onset'] is not None else None
        delta=None if mapped is None or re['onset'] is None else re['onset']-mapped
        state='unresolved_onset' if delta is None else ('consistent_onsets' if abs(delta)<=.5 else 'conflicting_onsets')
        result.append(dict(left=i,right=j,state=state,left_evidence=le,right_evidence=re,mapped_start=mapped,delta=delta))
    paired=set(match.values())
    for j,line in enumerate(rr):
        if j not in paired:result.append(dict(left=None,right=j,state='occurrence_ambiguous' if b[j] in a else 'only_right_source',right_evidence=evidence(line)))
    return dict(left_recording_sha=lp['recording_sha256'],right_recording_sha=rp['recording_sha256'],
                left_lyrics_sha=lp['lyrics_sha256'],right_lyrics_sha=rp['lyrics_sha256'],ordered_common_lines=total,
                ambiguous_ranks=ambiguous,lines=result,action='review_only')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('left',type=Path);p.add_argument('right',type=Path);p.add_argument('--map',type=Path)
    p.add_argument('--left-text',type=Path);p.add_argument('--right-text',type=Path)
    args=p.parse_args();mapping=json.loads(args.map.read_text()) if args.map else None
    left,right=load(args.left,args.left_text),load(args.right,args.right_text)
    record=compare(left,right,mapping)
    record.update(left_receipt=sha(args.left/'complete.json'),right_receipt=sha(args.right/'complete.json'),map_sha=sha(args.map) if args.map else None)
    folder=Path(__file__).resolve().parent/'private/source-reviews';folder.mkdir(exist_ok=True)
    import hashlib
    name=hashlib.sha256(json.dumps(record,sort_keys=True).encode()).hexdigest()
    dest=folder/(name+'.json')
    if dest.exists() and json.loads(dest.read_text())!=record:raise ValueError('review integrity')
    atomic(dest,record);print(dest)
if __name__=='__main__':main()
