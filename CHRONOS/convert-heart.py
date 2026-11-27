"""Convert pinned HF Whisper weights using the installed whisper.cpp mapping.
Read safetensors one tensor at a time; preserve 1D and positional weights F32.
"""
import ast,hashlib,json,struct,sys
from pathlib import Path
import numpy as np
import os, time
root=Path(__file__).resolve().parent
src=Path(sys.argv[1]);dest=Path(sys.argv[2])
cfg=json.loads((src/"config.json").read_text())
gen=json.loads((src/"generation_config.json").read_text())
assert (cfg["d_model"],cfg["encoder_layers"],cfg["decoder_layers"],cfg["num_mel_bins"],cfg["vocab_size"])==(1024,24,24,80,51865)
assert gen["alignment_heads"]==[[13,15],[15,4],[15,15],[16,1],[20,0],[23,4]]
assert cfg["max_source_positions"]==1500 and cfg["max_target_positions"]==448
converter=Path.home()/".local/share/hyprwhspr/pywhispercpp-src/whisper.cpp/models/convert-h5-to-ggml.py"
tree=ast.parse(converter.read_text())
mapping=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="conv_map" for t in n.targets))
tokens=json.loads((src/"vocab.json").read_text())
assert len(tokens)==50258 and set(tokens.values())==set(range(50258))
bs=list(range(33,127))+list(range(161,173))+list(range(174,256))
cs=bs[:];n=0
for b in range(256):
 if b not in bs:bs.append(b);cs.append(256+n);n+=1
byte_decoder={chr(c):b for b,c in zip(bs,cs)}
mel=np.array(json.loads((src/"preprocessor_config.json").read_text())["mel_filters"],dtype="<f4")
assert mel.shape==(80,201) and np.isfinite(mel).all()
partial=dest.with_suffix(".part")
assert not partial.exists() and not dest.exists()
with (src/"model.safetensors").open("rb") as f,partial.open("xb") as out:
 size=struct.unpack("<Q",f.read(8))[0]
 assert size<8000000
 table=json.loads(f.read(size))
 base=f.tell()
 keys=sorted(k for k in table if k!="__metadata__")
 assert "proj_out.weight" not in keys
 assert "model.decoder.embed_tokens.weight" in keys
 out.write(struct.pack("<12i",0x67676d6c,cfg["vocab_size"],1500,1024,16,24,448,1024,16,24,80,1))
 out.write(struct.pack("<2i",*mel.shape));mel.tofile(out)
 out.write(struct.pack("<i",len(tokens)))
 for token,_ in sorted(tokens.items(),key=lambda z:z[1]):
  raw=bytes(byte_decoder[c] for c in token)
  out.write(struct.pack("<i",len(raw)));out.write(raw)
 written=set()
 for i,key in enumerate(keys):
  if key=="proj_out.weight":continue
  assert key.startswith("model."),key
  nn=key.split(".")[1:]
  if nn[1]=="layers":
   nn[1]="blocks";part=".".join(nn[3:-1])
   mapped=("attn.key" if nn[0]=="encoder" else "cross_attn.key") if part=="encoder_attn.k_proj" else mapping[part]
   name=".".join(nn[:3]+[mapped]+nn[-1:])
  else:
   name=".".join(nn);name=mapping.get(name,name)
  assert name not in written;written.add(name)
  meta=table[key]
  assert meta["dtype"]=="F32"
  left,right=meta["data_offsets"]
  assert right-left==4*np.prod(meta["shape"])
  f.seek(base+left)
  x=np.fromfile(f,dtype="<f4",count=(right-left)//4).reshape(meta["shape"]).squeeze()
  os.posix_fadvise(f.fileno(),base+left,right-left,os.POSIX_FADV_DONTNEED)
  if name in ("encoder.conv1.bias","encoder.conv2.bias"):x=x.reshape(-1,1)
  f32=x.ndim<2 or name in ("encoder.conv1.bias","encoder.conv2.bias","encoder.positional_embedding","decoder.positional_embedding")
  x=np.ascontiguousarray(x,dtype="<f4" if f32 else "<f2")
  bname=name.encode()
  out.write(struct.pack("<3i",x.ndim,len(bname),0 if f32 else 1))
  out.write(struct.pack("<"+"i"*x.ndim,*reversed(x.shape)))
  out.write(bname);x.tofile(out)
  if x.nbytes>1000000:
   out.flush()
   os.fdatasync(out.fileno())
   os.posix_fadvise(out.fileno(),0,0,os.POSIX_FADV_DONTNEED)
   time.sleep(.015)
  if (i+1)%100==0:print(f"Conversion : {i+1}/{len(keys)} tenseurs",flush=True)
 out.flush()
 import os
 os.fsync(out.fileno())
assert 1_400_000_000<partial.stat().st_size<1_700_000_000
partial.replace(dest)
with dest.open("rb") as f:sha=hashlib.file_digest(f,"sha256").hexdigest()
(dest.parent/"conversion.json").write_text(json.dumps({"sha256":sha,"bytes":dest.stat().st_size,"tensors":len(written),"source_revision":"ee842de9aeec454236badef2205dea47a1fd8410","source_sha256":"9e09145b687c26330da96ad2d7ca1fe542d46247700a43a3156b924a6b6e6a07"}))
print("Conversion F16 terminée",dest.stat().st_size,"octets",flush=True)
