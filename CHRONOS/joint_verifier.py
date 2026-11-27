"""A recording-independent acoustic decision score. No text or gold enters a feature."""
import math
import numpy as np

def features(rows,checks):
    if len(rows)!=len(checks):raise ValueError('feature cardinality')
    matrix=np.zeros((len(rows),8));available=np.zeros(len(rows),dtype=bool)
    for i,(row,p) in enumerate(zip(rows,checks)):
        if not row or not p or not row['phones']:continue
        times=[t for _,t in row['phones']]
        duration=row['end']-row['start']
        if duration<=0:continue
        adjacent=[checks[j]['information'] for j in (i-1,i+1) if 0<=j<len(checks) and checks[j] and rows[j]
                  and max(rows[j]['start']-row['end'],row['start']-rows[j]['end'])<=1.0]
        gaps=np.diff([*times,row['end']])
        x=[p['logp'],p['information'],p['minimum'],row['margin'],row['min_margin'],
           math.log(max(.01,duration/len(times))),math.log(max(.01,float(gaps.max()))),
           float(np.mean(adjacent)) if adjacent else 0.]
        if all(map(math.isfinite,x)):
            matrix[i]=np.clip(x,-20,20);available[i]=True
    return matrix,available

def fit(groups):
    # Conditions with more words or more injected tokens cannot outweigh
    # another fit artist or class. Inference returns an uncalibrated score.
    x=np.vstack([g for g,y in groups]);y=np.concatenate([np.full(len(g),y) for g,y in groups])
    w=np.concatenate([np.full(len(g),1/(len(groups)*len(g))) for g,y in groups])
    mu=w@x;sd=np.maximum(np.sqrt(w@(x-mu)**2),1e-3)
    X=np.column_stack((np.ones(len(x)),(x-mu)/sd))
    coeff=np.zeros(X.shape[1]);penalty=np.diag([0.]+[.05]*(len(coeff)-1))
    for _ in range(30):
        p=1/(1+np.exp(-np.clip(X@coeff,-40,40)))
        gradient=X.T@(w*(p-y))+penalty@coeff
        curvature=X.T@((w*p*(1-p))[:,None]*X)+penalty
        step=np.linalg.solve(curvature,gradient);coeff-=step
        if np.max(np.abs(step))<1e-10:break
    return dict(mean=mu.tolist(),scale=sd.tolist(),coefficients=coeff.tolist())

def predict(rows,checks,model):
    x,valid=features(rows,checks);coef=np.asarray(model['coefficients'])
    z=coef[0]+((x-np.asarray(model['mean']))/np.asarray(model['scale']))@coef[1:]
    score=1/(1+np.exp(-np.clip(z,-40,40)))
    return [float(v) if ok else None for v,ok in zip(score,valid)]
