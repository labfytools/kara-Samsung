"""Read just the selected MUSDB18-HQ mixes via verified HTTP ranges."""
import hashlib,io,json,struct,zlib,zipfile,csv
from pathlib import Path
import requests
from common import atomic,sha
class Remote(io.RawIOBase):
    def __init__(self,url,size):
        self.url=url;self.size=size;self.pos=0;self.start=0;self.buf=b''
    def seek(self,n,whence=0):
        self.pos=(0,self.pos,self.size)[whence]+n
        if self.pos<0:raise OSError('negative seek')
        return self.pos
    def tell(self):return self.pos
    def seekable(self):return True
    def read(self,size=-1):
        if size<0:size=self.size-self.pos
        size=min(size,self.size-self.pos)
        if not 0<=size<=100*1024**2:raise ValueError('remote read bound')
        if not size:return b''
        if not self.start<=self.pos or self.pos+size>self.start+len(self.buf):
            end=min(self.size,self.pos+max(size,131072))-1
            # A distinct query key avoids intermediaries serving a cached
            # response for a different byte interval.
            r=requests.get(self.url,params={'range_start':self.pos,'end':end},headers={'Range':f'bytes={self.pos}-{end}'},stream=True,timeout=35)
            with r:
                if r.status_code!=206 or r.headers.get('Content-Range')!=f'bytes {self.pos}-{end}/{self.size}':raise ValueError('range rejected')
                self.buf=r.raw.read(end-self.pos+1)
                if len(self.buf)!=end-self.pos+1:raise EOFError('short ZIP range')
            self.start=self.pos
        a=self.pos-self.start;self.pos+=size
        return self.buf[a:a+size]
def main():
    data=requests.get('https://zenodo.org/api/records/3338373',timeout=20).json()['files'][0]
    annotations=requests.get('https://zenodo.org/api/records/15547046',timeout=20).json()['files']
    with zipfile.ZipFile(Remote(data['links']['self'],data['size'])) as archive:
        for idx,ann in enumerate(sorted(annotations,key=lambda r:r['key'].casefold())[:2]):
            song=ann['key'].removesuffix('_align.csv')
            info=next(i for i in archive.infolist() if i.filename.endswith('test/'+song+'/mixture.wav'))
            name='musdb'+str(idx+1)
            d=Path('private/external')/name;d.mkdir(parents=True,exist_ok=True)
            if info.file_size>100*1024**2:raise ValueError('track bound')
            receipt=d/'origin.json'
            if receipt.exists():
                saved=json.loads(receipt.read_text())
                if (saved['member']==info.filename and saved['crc32']==info.CRC
                    and sha(d/'audio.wav')==saved['audio_sha'] and sha(d/'annotation.csv')==saved['reference_sha']):
                    continue
                raise ValueError('existing MUSDB evidence differs')
            # Force a single bounded retrieval of the compressed payload.
            archive.fp.seek(info.header_offset)
            header=archive.fp.read(30)
            a,b=struct.unpack_from('<HH',header,26)
            archive.fp.seek(info.header_offset+30+a+b)
            packed=archive.fp.read(info.compress_size)
            if info.compress_type==zipfile.ZIP_DEFLATED:
                decoder=zlib.decompressobj(-15)
                raw=decoder.decompress(packed,info.file_size+1)
                if not decoder.eof or decoder.unused_data:raise ValueError('invalid ZIP payload')
            elif info.compress_type==zipfile.ZIP_STORED:raw=packed
            else:raise ValueError('unsupported ZIP compression')
            if len(raw)!=info.file_size or zlib.crc32(raw)!=info.CRC:raise ValueError('ZIP CRC')
            (d/'audio.wav').write_bytes(raw)
            resp=requests.get(ann['links']['self'],timeout=20);resp.raise_for_status()
            if hashlib.md5(resp.content).hexdigest()!=ann['checksum'].split(':')[1]:raise ValueError('annotation checksum')
            (d/'annotation.csv').write_bytes(resp.content)
            atomic(d/'origin.json',dict(record='3338373',annotation='15547046',member=info.filename,crc32=info.CRC,audio_sha=sha(d/'audio.wav'),reference_sha=sha(d/'annotation.csv')))
            print(name,song,info.file_size,flush=True)
if __name__=='__main__':main()
