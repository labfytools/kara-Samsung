"""Map explicitly identified naming differences in the two English/upstream attention containers."""
def load_backbone(layer,source,block_type):
    import torch.nn as nn
    # SingAlign records the residual block and squeeze/excitation by name.
    # Upstream wraps the same two typed layers in a sequential container.
    wrappers=[f'{path}.' if path else '' for path,module in layer.named_modules()
        if isinstance(module,nn.Sequential) and len(module)==2 and isinstance(module[0],block_type)
        and type(module[1]).__name__=='SEAttention']
    result={};accounted=set();reshaped=0
    for target,tensor in layer.state_dict().items():
        key=target
        for prefix in wrappers:
            if key.startswith(prefix+'0.'):key=prefix+'block.'+key[len(prefix)+2:];break
            if key.startswith(prefix+'1.'):key=prefix+'attention.'+key[len(prefix)+2:];break
        key=key.replace('.attention.fc.2.weight','.attention.excite.0.weight').replace('.attention.fc.4.weight','.attention.excite.2.weight')
        if key not in source or key in accounted:raise ValueError('unmapped or duplicate trained tensor '+key)
        value=source[key]
        if value.shape!=tensor.shape:
            # A 1x1 convolution on an already pooled T=1 channel vector is
            # the matrix multiplication used by the upstream linear layer.
            if not ('.attention.excite.' in key and value.ndim==3 and value.shape[-1]==1 and value.shape[:-1]==tensor.shape):
                raise ValueError('incompatible '+key+' '+str(tuple(value.shape))+' -> '+str(tuple(tensor.shape)))
            value=value.squeeze(-1);reshaped+=1
        result[target]=value;accounted.add(key)
    if accounted!=set(source):raise ValueError('unused trained backbone keys')
    layer.load_state_dict(result,strict=True)
    return dict(tensors=len(result),singleton_convolutions=reshaped)
