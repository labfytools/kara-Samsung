"""Disjoint supplemental perturbations with language-specific frequent words."""
def additional(lines,french):
    words=[s for line in lines for s in line];n=len(words)
    source=list(range(n))
    for name,alternates in [
        ('local_common',['maison','fait','rue','jour'] if french else ['hand','go','street','day']),
        ('local_near',{'moi':'toi','je':'jeu','pas':'bas','le':'la','mes':'tes','dans':'dent'} if french else {'the':'thee','day':'say','in':'inn','be':'bee','to':'two','we':'me','for':'four'}),
        ('homophone',{'et':'est','ses':'ces','mes':'mais','sans':'sang','on':'ont','la':'là','son':'sont'} if french else {'i':'eye','for':'four','to':'two','one':'won','no':'know','see':'sea','your':"you're",'so':'sew'})]:
        changed=words.copy();ids=source.copy()
        if isinstance(alternates,dict):
            used=set()
            for i,w in enumerate(words):
                k=w.casefold()
                if k in alternates and k not in used and len(used)<4:
                    changed[i]=alternates[k];ids[i]=None;used.add(k)
        else:
            for k,w in enumerate(alternates,1):
                i=n*k//5
                if words[i].casefold()!=w:changed[i]=w;ids[i]=None
        if None in ids:yield name,changed,ids
    cut=sum(len(line) for line in lines[:len(lines)//3])
    extra=lines[0]+lines[1]
    yield 'extra_section',words[:cut]+extra+words[cut:],source[:cut]+[None]*len(extra)+source[cut:]
