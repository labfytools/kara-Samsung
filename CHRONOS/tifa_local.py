"""Local TIFA realignment, using only automatic vocal-CTC windows."""
import hashlib,json,re,subprocess,sys,tempfile,time,wave
from pathlib import Path
from common import atomic,sha

PKG=Path.home()/'.local/share/kara/models/tifa-cpp-v0.2.0-f16'
BIN=next(PKG.rglob('tifa'))
WEIGHTS=next(PKG.rglob('tifa.gguf'))
VOCAB=PKG/'ds_cmudict-07b.txt'
def intervals(path):
    tiers=re.split(r'(?m)^\s*item \[\d+\]:\s*$',path.read_text())
    tier=next(t for t in tiers if re.search(r'name\s*=\s*"phones"',t))
    return [(label.removeprefix('en/'),float(a),float(b)) for a,b,label in re.findall(r'xmin\s*=\s*([-+.\deE]+)\s*\n\s*xmax\s*=\s*([-+.\deE]+)\s*\n\s*text\s*=\s*"([^"]*)"',tier) if label not in ('','SP','sil','pau')]

def predict(name,audio,text,coarse):
    dictionary={}
    for l in VOCAB.read_text().splitlines():
        if '\t' in l:
            word,phones=l.split('\t',1);dictionary.setdefault(word.casefold(),phones.split())
    raw=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-threads','1','-i',str(audio),'-t','601','-ac','1','-ar','48000','-f','s16le','-'],timeout=90)
    if len(raw)>600*96000:raise ValueError('duration')
    idx=0;results=[];filepath=Path('private/tifa')/(name+'.json')
    filepath.parent.mkdir(exist_ok=True)
    tic=time.monotonic()
    for line in text.read_text().splitlines():
        w=line.split();rows=coarse[idx:idx+len(w)]
        ps=[dictionary.get(k.casefold().replace('’',"'")) for k in w]
        result=[None]*len(w)
        if w and all(ps) and all(rows):
            a=max(0,rows[0]['start']-.70)
            b=min(len(raw)/96000,rows[-1]['end']+.70)
            if idx and coarse[idx-1]:
                a=max(a,min(rows[0]['start']-.20,(coarse[idx-1]['end']+rows[0]['start'])/2))
            if idx+len(w)<len(coarse) and coarse[idx+len(w)]:
                b=min(b,max(rows[-1]['end']+.20,(coarse[idx+len(w)]['start']+rows[-1]['end'])/2))
            left=max(0,round(a*48000));right=min(len(raw)//2,round(b*48000))
            if .45<(right-left)/48000<35:
                with tempfile.TemporaryDirectory(dir='private') as tmp:
                    folder=Path(tmp).resolve()
                    with wave.open(str(folder/'clip.wav'),'wb') as wav:
                        wav.setparams((1,2,48000,0,'NONE','not compressed'))
                        wav.writeframes(raw[left*2:right*2])
                    flat=[v for phones in ps for v in phones]
                    (folder/'ph.txt').write_text(' '.join(flat))
                    cmd=['bwrap','--unshare-net','--die-with-parent','--ro-bind','/usr','/usr','--symlink','usr/lib','/lib','--symlink','usr/lib','/lib64','--dev','/dev','--proc','/proc','--tmpfs','/tmp','--dev-bind','/dev/dri','/dev/dri','--ro-bind','/sys','/sys','--ro-bind',str(BIN.parent),'/engine','--bind',str(folder),'/work','--chdir','/work','--setenv','HOME','/tmp','--setenv','LD_LIBRARY_PATH','/engine','/engine/tifa','align','clip.wav','-m','/engine/models/tifa.gguf','--phones-file','ph.txt','-l','en','--backend','vulkan','--skip-handling','preserve','--fill-gaps','','--output-formats','textgrid','-o','/work']
                    proc=subprocess.run(cmd,capture_output=True,timeout=90)
                    if proc.returncode:raise RuntimeError(proc.stderr[-800:])
                    obs=intervals(next(folder.glob('*.TextGrid')))
                    if [s for s,_,_ in obs]==flat:
                        j=0
                        for i,phones in enumerate(ps):
                            part=obs[j:j+len(phones)];j+=len(phones)
                            if all(e>s for _,s,e in part):
                                result[i]=dict(start=left/48000+part[0][1],end=left/48000+part[-1][2],phones=[[s,left/48000+t] for s,t,e in part])
        results+=result;idx+=len(w)
        atomic(filepath,dict(rows=results,complete=idx==len(coarse),seconds=time.monotonic()-tic))
    assert idx==len(coarse)
if __name__=='__main__':
    name=sys.argv[1]
    predict(name,Path('private/umx')/name/'vocals.wav',Path('private/inputs')/name/'lyrics.txt',json.loads((Path('private/multilingual')/(name+'-umx')/'clean.json').read_text())['rows'])
