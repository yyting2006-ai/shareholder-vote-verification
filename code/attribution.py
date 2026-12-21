"""Ex post accounting for the matched cap and matched volume contrasts.
Every intermediate uses observable categories. The ordering is a choice of decomposition.
"""
from pathlib import Path
import numpy as np
import pandas as pd
from resample import draws,interval
from filings import D
from decisions import WAGE
A=D/'analysis'

def components(x):
    # First row is the observed portfolio. Rows 1..10000 are paired issuer resamples.
    x=x.sort_values('task',ignore_index=True)
    w=np.vstack([np.ones((1,len(x)),dtype=np.int16),draws(x.symbol)])
    counts={}
    for state in ('single','conflict','none','invariant'):
        hit=x.state.eq(state)
        assert (x.loc[hit,'resolved']==int(state in ['single','invariant'])).all()
        counts[state]=(w@hit.to_numpy(int),w@(hit&x.actual.eq(1)).to_numpy(int))
    for state in ('single','invariant'):
        for m in ('fn','fp'):
            counts[(state,m)]=w@(x.state.eq(state)&x[m].eq(1)).to_numpy(int)
    N=w.sum(1)
    assert (N==sum(counts[c][0] for c in ('single','conflict','none','invariant'))).all()
    return N,counts

def path(n,g,cap):
    # Priority path. Resolve conflicts, empty sets, then remaining ambiguous tallies.
    # "stop" withholds invariant decisions too. "release" issues the common action.
    # Their contrast thus assigns any action gain to the informational step.
    c,cp=g['conflict'];e,ep=g['none'];a,ap=g['invariant']
    gaps=c+e+a
    k=np.minimum(np.floor(n*cap+1.e-10),gaps)
    cc=np.minimum(c,k)
    ce=np.minimum(e,k-cc)
    ca=k-cc-ce
    assert ((ca>=0)&(ca<=a)).all()
    def missed(y,s,b):return y*(1-b/np.maximum(s,1))
    mid=missed(cp,c,cc)+missed(ep,e,ce)
    single_fn=g['single','fn'];single_fp=g['single','fp']
    def value(vol,fn_extra,fp_extra=0):
        fn=single_fn+fn_extra;fp=single_fp+fp_extra
        fee=vol*.1
        bad=5*fn+fp
        return dict(reviews=vol,expected_fn=fn,expected_fp=fp,loss100=100*(bad+fee)/n,
                    decision100=100*bad/n,review100=100*fee/n,wages5=vol*WAGE/12)
    return {'uniform':value(k,missed(cp+ep+ap,gaps,k)),
            'priority':value(k,mid+missed(ap,a,ca)),
            'stop':value(cc+ce,mid+ap),
            'release':value(cc+ce,mid+g['invariant','fn'],g['invariant','fp']),
            'matched_volume':value(cc+ce,missed(cp+ep+ap,gaps,cc+ce))}

def run():
    items=pd.read_csv(A/'set_items.csv').query('cut==.30 and policy=="set"')
    points=pd.read_csv(A/'set_curves.csv').query('cut==.30').set_index(['split','policy','cap'])
    previous=pd.read_csv(A/'set_ci.csv').query('metric=="loss_0.1" and lhs=="unique" and rhs=="set"').set_index('split')
    records=[];effects=[]
    for s,part in items.groupby('split'):
        n,t=components(part)
        for cap in [0,.02,.05,.10,.15,.2,.25,.5,1]:
            out=path(n,t,cap)
            for nm,h in out.items():
                if nm in ('uniform','release'):
                    x=points.loc[(s,'unique' if nm=='uniform' else 'set',cap)]
                    assert np.allclose([h[k][0] for k in ('reviews','expected_fn','expected_fp','loss100')],
                                       [x.examined,x.miss,x.fp,x.loss100])
                records.append(dict(split=s,cap=cap,path=nm,n=n[0],**{k:v[0]for k,v in h.items()}))
            vals={}
            for name,l,r in [('prioritize','uniform','priority'),('stop_early','priority','stop'),
                             ('release_decision','stop','release'),('combined','uniform','release'),
                             ('same_volume','matched_volume','release')]:
                a=out[l];b=out[r]
                ds=a['loss100']-b['loss100'];lo,hi=interval(ds[1:])
                vals[name]=ds
                if name=='combined' and cap==.1:
                    assert np.allclose([ds[0],lo,hi],previous.loc[s,['value','lo','hi']].astype(float)),s
                effects.append(dict(split=s,cap=cap,effect=name,lhs=l,rhs=r,reviews=a['reviews'][0]-b['reviews'][0],
                    gain100=ds[0],lo=lo,hi=hi,decision100=a['decision100'][0]-b['decision100'][0],
                    review100=a['review100'][0]-b['review100'][0]))
            assert np.allclose(vals['prioritize']+vals['stop_early']+vals['release_decision'],vals['combined'])
    for name,rows in [('review_path',records),('review_components',effects)]:
        x=pd.DataFrame(rows)
        x.to_csv(A/(name+'.csv'),index=False,float_format='%.14g')
        print(x.query('split=="mid" and cap==.1').round(4).to_string(index=False))
if __name__=='__main__':run()
