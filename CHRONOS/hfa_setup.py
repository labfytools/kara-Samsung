"""Restore only pinned model and upstream network files for the local English diagnostic."""
import ast,json,os,tempfile,urllib.request
from pathlib import Path
from common import sha
plan=json.loads(Path('hfa-design.json').read_text())
def fetch(url,target,digest):
    if target.exists():
        if sha(target)!=digest:raise ValueError('different existing file '+str(target))
        return
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as out:
        part=Path(out.name)
        try:
            with urllib.request.urlopen(url,timeout=50) as response:
                while data:=response.read(1<<20):
                    out.write(data)
                    if out.tell()>400*1024**2:raise ValueError('bound')
            out.flush();os.fsync(out.fileno());out.close()
            if sha(part)!=digest:raise ValueError('integrity '+str(target))
            os.link(part,target)
        finally:part.unlink(missing_ok=True)
def main():
    upstream=Path('private/hfa-upstream')
    for name,digest in plan['source_files'].items():
        fetch('https://raw.githubusercontent.com/wolfgitpr/HubertFA/'+plan['revision']+'/'+name,upstream/name,digest)
    for name,h in plan['encoder_files'].items():
        fetch(plan['encoder']+'/resolve/'+plan['encoder_rev']+'/'+name,Path('private/hfa/hubert')/name,h)
    fetch(plan['head']+'/resolve/'+plan['head_rev']+'/hfa-english-fullweak-v2.ckpt',Path('private/hfa/hfa.ckpt'),plan['head_sha'])
    # Keep upstream inference methods verbatim, dropping only unavailable
    # plotting imports or functions. No training code or remote entry point runs.
    for file,out,keep in [('decoder','decoder_chronos',{'sigmoid','softmax','log_softmax','AlignmentDecoder'}),
                          ('binarize_util','curves_chronos',{'PowerCurveComputer','get_curves'})]:
        src=(upstream/'tools'/(file+'.py')).read_text();module=ast.parse(src)
        prefix='import numpy as np\nfrom tools.align_word import Phoneme, Word, WordList\n' if file=='decoder' else 'import torch\nfrom torch import nn\npower_computer=None\n'
        target=upstream/'tools'/(out+'.py');target.write_text(prefix+'\n\n'.join(ast.get_source_segment(src,item) for item in module.body if getattr(item,'name','') in keep)+'\n')
if __name__=='__main__':main()
