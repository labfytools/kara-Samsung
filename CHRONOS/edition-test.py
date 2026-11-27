"""Exercise a known edit using an automatic source proposal and audio-only clock fit."""
import csv,json,sys,subprocess,wave
from pathlib import Path
from common import sha,atomic
from editions import compare
from score import metrics
def main(name):
    c=json.load(open('results/corpus.json'))[name];p=Path(c['folder']);master=p/'audio.mp3'
    base=Path('private/edit');base.mkdir(exist_ok=True)
    # This edit is chosen using duration alone. Annotations are opened only
    # after fitting the match and transferring the acoustic observations.
    src=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-threads','1','-i',str(master),'-t','600','-ac','1','-ar','16000','-f','s16le','-'],timeout=90)
    samples=len(src)//2;cut=int(samples*.67);prefix=16000;newrate=16640
    edited=base/(name+'.wav')
    with wave.open(str(edited),'wb') as f:
        f.setparams((1,2,newrate,0,'NONE','not compressed'));f.writeframes(b'\0\0'*prefix+src[:cut*2])
    fit=compare(edited,master)
    obs=json.load(open(f'private/multilingual/{name}-umx/clean.json'))
    mapping=fit['mapping'];transferred=[]
    for r in obs['rows']:
        if not mapping or not r:transferred.append(None);continue
        rate=mapping['target_seconds_per_source_second'];offset=mapping['offset']
        start=(r['start']-offset)/rate;end=(r['end']-offset)/rate
        # Keep a local corroborating landmark near the specific word.
        # The original lyric survives even outside the proven common audio.
        anchors=[x for x in fit['anchors'] if x[2]>=.6 and x[3]>=.06 and abs(x[1]-(rate*x[0]+offset))<=.25]
        valid=any(abs(start-x[0])<=1.6 for x in anchors) and 0<=start<end<=fit['source_seconds']
        transferred.append(dict(start=start,end=end) if valid else None)
    # Scoring oracle knows the crop and playback ratio, never the predictor.
    truth=[];index=[];removed=[];false=0
    for i,r in enumerate(csv.DictReader((p/'manual.csv').open())):
        a,b=float(r['word_start']),float(r['word_end'])
        if b<=cut/16000:
            index.append(len(truth));truth.append(((a*16000+prefix)/newrate,(b*16000+prefix)/newrate))
        else:
            index.append(None);removed.append(i)
            if transferred[i]:false+=1
    report=dict(master_sha=sha(master),edit_sha=sha(edited),transformation=dict(prefix_samples=prefix,crop_samples=cut,source_rate=16000,playback_rate=newrate),
        matching=fit,remaining=len(truth),removed_or_cut=len(removed),absent_accepted=false,
        performance=metrics(transferred,index,truth,[]),source_method='Huang UMX inferred, no oracle',elapsed_backend='CPU')
    atomic(Path('results')/('edit-'+name+'.json'),report)
if __name__=='__main__':main(sys.argv[1])
