"""Independently read the serialized GGML and verify every rounded source coefficient."""
import ast,json,math,os,struct
from pathlib import Path
import numpy as np
from common import atomic,sha
def readn(stream,n):
    data=stream.read(n)
    if len(data)!=n:raise ValueError('truncated model')
    return data
def integers(stream,n):return struct.unpack('<'+'i'*n,readn(stream,4*n))
def hf_name(name):
    # Decode canonical GGML identifiers in the reverse direction. Decoder
    # encoder_attn is cross attention, decoder self_attn is a separate matrix.
    special={'encoder.positional_embedding':'encoder.embed_positions.weight','decoder.positional_embedding':'decoder.embed_positions.weight',
             'decoder.token_embedding.weight':'decoder.embed_tokens.weight'}
    if name in special:return 'model.'+special[name]
    if '.blocks.' not in name:
        return 'model.'+name.replace('encoder.ln_post.','encoder.layer_norm.').replace('decoder.ln.','decoder.layer_norm.')
    side,_,level,*middle,field=name.split('.')
    parts='.'.join(middle)
    table={'attn_ln':'self_attn_layer_norm','cross_attn_ln':'encoder_attn_layer_norm','mlp_ln':'final_layer_norm','mlp.0':'fc1','mlp.2':'fc2'}
    if parts not in table:
        att,part=middle
        parts={'attn':'self_attn','cross_attn':'encoder_attn'}[att]+'.'+{'query':'q_proj','key':'k_proj','value':'v_proj','out':'out_proj'}[part]
    else:parts=table[parts]
    return '.'.join(['model',side,'layers',level,parts,field])
def main():
    src=Path.home()/'.local/share/kara/models/HeartTranscriptor-oss-pinned'
    f16=Path('private/heart/medium.bin');original=src/'model.safetensors'
    with original.open('rb') as raw,f16.open('rb') as inp:
        header_len=struct.unpack('<Q',readn(raw,8))[0];table=json.loads(readn(raw,header_len));base=raw.tell()
        if integers(inp,12)!=(0x67676d6c,51865,1500,1024,16,24,448,1024,16,24,80,1):raise ValueError('architecture')
        shape=integers(inp,2)
        mel=np.frombuffer(readn(inp,4*math.prod(shape)),'<f4').reshape(shape)
        if not np.array_equal(mel,np.array(json.load((src/'preprocessor_config.json').open())['mel_filters'],dtype='f')):raise ValueError('mel filters')
        size,=integers(inp,1);tokens=[readn(inp,integers(inp,1)[0]) for i in range(size)]
        from transformers.models.gpt2.tokenization_gpt2 import bytes_to_unicode
        byte_map=bytes_to_unicode()
        vocab=json.loads((src/'vocab.json').read_text())
        if any(vocab.get(''.join(byte_map[v] for v in t))!=i for i,t in enumerate(tokens)):raise ValueError('token table')
        seen=set();count=0;f32=0;f16_count=0
        while inp.tell()<f16.stat().st_size:
            rank,n,typ=integers(inp,3)
            if not (0<rank<=4 and 0<n<250 and typ in (0,1)):raise ValueError('tensor descriptor')
            dims=integers(inp,rank)[::-1];key=hf_name(readn(inp,n).decode());m=table[key]
            if key in seen or math.prod(dims)!=math.prod(m['shape']):raise ValueError('tensor identity')
            wanted=tuple(m['shape'])
            if key in ('model.encoder.conv1.bias','model.encoder.conv2.bias'):wanted=(wanted[0],1)
            if dims!=wanted:raise ValueError(('shape',key,dims,wanted))
            seen.add(key);left,right=m['data_offsets'];raw.seek(base+left)
            dtype='<f2' if typ==1 else '<f4'
            for off in range(0,math.prod(dims),262144):
                k=min(262144,math.prod(dims)-off)
                source=np.frombuffer(readn(raw,4*k),'<f4')
                dest=readn(inp,np.dtype(dtype).itemsize*k)
                if source.astype(dtype).tobytes()!=dest:raise ValueError('coefficient '+key)
                count+=k
            if typ:f16_count+=1
            else:f32+=1
            os.posix_fadvise(raw.fileno(),base+left,right-left,os.POSIX_FADV_DONTNEED)
        if seen!=set(table)-{'__metadata__'}:raise ValueError('missing tensors')
    atomic(Path('results/heart-integrity.json'),dict(source_sha=sha(original),converted_sha=sha(f16),mel_shape=shape,vocabulary=size,
        tensors=len(seen),f32_tensors=f32,f16_tensors=f16_count,verified_coefficients=count,mismatched_coefficients=0,
        decoder_equivalence_to_transformers='not measured'))
if __name__=='__main__':main()
