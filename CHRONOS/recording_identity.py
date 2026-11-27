"""Exact file and decoded-sample identity. Acoustic similarity has its own evidence."""
import hashlib,subprocess
from pathlib import Path
from common import sha

def pcm_identity(audio):
    # Fixed stereo, little-endian signed 24 bit, 44.1 kHz. A tag or lossless
    # rewrap can change file bytes while preserving this signal identity.
    cmd=['ffmpeg','-nostdin','-v','error','-threads','1','-protocol_whitelist','file,pipe,crypto',
         '-i',str(audio),'-map','0:a:0','-vn','-t','600.02','-ac','2','-ar','44100',
         '-flags','+bitexact','-f','s24le','-c:a','pcm_s24le','-']
    digest=hashlib.sha256();size=0
    with subprocess.Popen(cmd,stdout=subprocess.PIPE) as proc:
        try:
            while chunk:=proc.stdout.read(262144):
                size+=len(chunk)
                if size>600*44100*6:raise ValueError('decoded duration exceeds experimental domain')
                digest.update(chunk)
            if proc.wait(timeout=10)!=0 or not size or size%6:raise ValueError('invalid decoded audio')
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
    return dict(format='pcm_s24le/stereo/44100',sha256=digest.hexdigest(),frames=size//6,seconds=size/(6*44100))
