"""Matched workload and capped comparisons of common action vs a uniform gap lottery.
The only inputs are archived proposal records, queue summaries and policy sensitivities.
Per-policy expectations integrate uniform ties exactly. Intervals are paired cluster percentiles.
"""
from pathlib import Path
import argparse,os
import numpy as np
import pandas as pd
W=Path(__file__).resolve().parents[1]
A=W/'analysis'
GROUPS=('later','external','reserve','mid')
SEED=20261220
COLUMNS=('n','true','single','wrong_pair','single_fn','single_fp','conflicts','cp','empty','ep',
         'agree','ap','agree_fn','agree_fp')
def clusters(x):
    b=x.state.eq('single'); c=x.state.eq('conflict'); e=x.state.eq('none'); a=x.state.eq('invariant')
    assert ((b.astype(int)+c+e+a)==1).all()
    assert x.task.is_unique and (x.unresolved.eq(1)==(c|e)).all()
    assert (x.actual==((10*np.where(x.rec=='FOR',x.A,x.F))>3*(x.A+x.F))).all()
    y=x.actual.eq(1)
    fn=y&x.action.eq(0); fp=(~y)&x.action.eq(1)
    z=pd.DataFrame(dict(n=1,true=y,single=b,wrong_pair=b&x.includes_truth.eq(0),single_fn=b&fn,
                        single_fp=b&fp,conflicts=c,cp=c&y,empty=e,ep=e&y,agree=a,ap=a&y,
                        agree_fn=a&fn,agree_fp=a&fp),index=x.index)
    assert tuple(z.columns)==COLUMNS
    return z.astype(np.int64).groupby(x.symbol,sort=True).sum()
def summarize(g,draws,seed):
    value=g.to_numpy(np.int64)
    row=value.sum(axis=0)
    h=len(g)
    out=np.zeros((draws+1,len(row)),dtype=np.int64)
    out[0]=row
    rng=np.random.default_rng(seed)
    for i in range(0,draws,500):
        w=rng.multinomial(h,np.ones(h)/h,size=min(draws-i,500))
        out[i+1:i+1+len(w)]=w@value
    return out
def eval_queue(tab,cap=.10):
    n,true,single,wrong_pair,sfn,sfp,c,cp,e,ep,a,ap,afn,afp=tab.T
    assert np.all(n==single+c+e+a)
    g=c+e+a
    k=np.minimum(g,np.floor(cap*n+1e-10).astype(int))
    qc=np.minimum(c,k)
    qe=np.minimum(e,k-qc)
    d=qc+qe
    frac=lambda b,v:b/np.maximum(1,v)
    referred=cp*frac(qc,c)+ep*frac(qe,e)
    ga=cp+ep+ap
    # Reference errors are common to both methods for singleton votes.
    target_fn=sfn+cp+ep-referred+afn
    target_fp=sfp+afp
    target_loss=5*target_fn+target_fp+.1*d
    parts=dict(n=n,true=true,gaps=g,gap_alerts=ga,conflicts=c,conflict_alerts=cp,empty=e,empty_alerts=ep,
               agreed=a,agreed_alerts=ap,remaining=c+e,decision_alerts=cp+ep,checks=d,singles=single,
               bad_singles=wrong_pair,single_fn=sfn,single_fp=sfp,target_reached=referred,
               target_protected=ga-(target_fn-sfn),target_fn=target_fn,target_fp=target_fp,target_loss=target_loss)
    for key,b in [('equal',d),('cap',k)]:
        fraction=frac(b,g);reached=ga*fraction
        fn=sfn+ga-reached
        loss=5*fn+sfp+.1*b
        parts.update({key+'_checks':b,key+'_reached':reached,key+'_fn':fn,key+'_fp':sfp,key+'_loss':loss,
                     key+'_only_decision_reached':(cp+ep)*fraction,
                     key+'_shared_flags_loss':5*(sfn+(cp+ep)*(1-fraction)+afn)+sfp+afp+.1*b})
    return parts
def combine(parts):
    return {n:sum(s[n]for s in parts)for n in parts[0]}
def measures(z):
    n=z['n'];scale=100/n
    vals={k:z[k]for k in ('n','true','gaps','gap_alerts','conflicts','conflict_alerts','empty','empty_alerts','agreed',
                      'agreed_alerts','remaining','decision_alerts','checks','singles','bad_singles','single_fn','single_fp',
                      'target_reached','target_protected','target_fn','target_fp')}
    vals['target_loss100']=z['target_loss']*scale
    for lab in ('equal','cap'):
        e={k.removeprefix(lab+'_'):val for k,val in z.items()if k.startswith(lab+'_')}
        gain=e['fn']-z['target_fn']
        incr=z['target_reached']-e['only_decision_reached']
        def pct(a,b):
            return np.divide(a*100,b,out=np.full(np.shape(b),np.nan,dtype=float),where=b>0)
        vals.update({lab+'_'+k:v for k,v in
          dict(checks=e['checks'],reached=e['reached'],fn=e['fn'],fp=e['fp'],loss100=e['loss']*scale,
               gain_alerts=gain,gain_alerts100=gain*scale,extra_referred=z['target_reached']-e['reached'],
               gain_coverage_pp=pct(gain,z['gap_alerts']),extra_decision_alerts=incr,
               gain_decision_pp=pct(incr,z['decision_alerts']),gain_loss100=(e['loss']-z['target_loss'])*scale,
               gain_equal_flags_loss100=(e['shared_flags_loss']-z['target_loss'])*scale).items()})
    return vals
def output(tables):
    for nm,rows in tables.items():
        pd.DataFrame(rows).to_csv(A/(nm+'.csv'),index=False,float_format='%.12g',lineterminator='\n')
def add_interval(rows,name,d):
    for k,v in d.items():
        vals=np.asarray(v[1:],float);vals=vals[np.isfinite(vals)]
        q=np.percentile(vals,[2.5,97.5]) if len(vals)else [np.nan,np.nan]
        rows.append(dict(population=name,metric=k,estimate=v[0],lo=q[0],hi=q[1],valid=len(vals),undefined=len(v)-1-len(vals)))
def sensitivity():
    # Algebraic check for arbitrary correction s and error h at the mid-cap workload.
    d=pd.read_csv(A/'set_sensitivity.csv').query("split=='mid' and cut==.30 and cap==.1")
    assert len(d)==240
    def raw(p,s,h,lam,c):
        if p=='nearest':return 1+11*c+11*h
        if p=='set':return 1+16*c+13*h+lam*3*(1-s)
        return 1+37*c+37*62/65*h+lam*3*(1-37/65*s)
    for a in d.itertuples():
        assert abs(100*raw(a.policy,a.correction,a.harm,a.ratio,a.cost)/a.n-a.loss100)<1e-8
    rows=[]
    for lam in (1,2,5,10,20):
        for c in (.05,.1,.2,.5):
            for h in (0,.01,.05,1):
                for s in (0,1):
                    first,second,third=[raw(p,s,h,lam,c)for p in ('nearest','set','unique')]
                    assert first<second<third
                    assert np.isclose(second-first,5*c+2*h+lam*3*(1-s))
                    assert np.isclose(third-second,21*c+(37*62/65-13)*h+lam*3*28/65*s)
                    rows.append(dict(miss_weight=lam,check_price=c,harm=h,correction=s,
                               set_minus_nearest100=100*(second-first)/377,unique_minus_set100=100*(third-second)/377,
                               correction_break_even_vs_unchecked=(16*c+13*h)/(3*lam)))
    return rows
def run(draws=10000):
    if not __debug__:raise RuntimeError('Run with assertions enabled')
    x=pd.read_csv(A/'set_items.csv').query("policy=='set' and split!='earlier' and cut==.30")
    assert x.task.is_unique and len(x)==1318 and x.symbol.nunique()==853
    assert x.groupby('symbol').split.nunique().max()==1
    assert x.query("state=='single'and wrong_action==1").symbol.tolist()==['UGI']
    ref=pd.read_csv(A/'review_path.csv').query('cap==.10').set_index(['split','path'])
    roster=[];intervals=[];leave=[]
    allgroups={name:clusters(x[x.split.eq(name)])for name in GROUPS}
    weights=np.random.SeedSequence(SEED).spawn(4)
    per={name:summarize(g,draws,seed)for (name,g),seed in zip(allgroups.items(),weights)}
    parts={name:eval_queue(z)for name,z in per.items()}
    for name,z in parts.items():
        v=measures(z)
        for lab,key in [('release','target'),('matched_volume','equal'),('uniform','cap')]:
            r=ref.loc[name,lab]
            assert np.allclose([z['checks' if key=='target' else key+'_checks'][0],v[key+'_fn'][0],v[key+'_fp'][0],v[key+'_loss100'][0]],
                               [r.reviews,r.expected_fn,r.expected_fp,r.loss100]),(name,lab)
        roster.append(dict(sample=name,issuers=len(allgroups[name]),**{k:a[0]for k,a in v.items()}))
        add_interval(intervals,name,v)
    pooled=combine(list(parts.values()))
    est=measures(pooled)
    assert pooled['checks'][0]==53 and pooled['cap_checks'][0]==119 and pooled['true'][0]==83
    assert pooled['gap_alerts'][0]==9 and pooled['decision_alerts'][0]==7 and pooled['target_reached'][0]==7
    assert pooled['target_protected'][0]==9 and pooled['gaps'][0]==178
    roster.append(dict(sample='pooled',issuers=x.symbol.nunique(),**{k:a[0]for k,a in est.items()}))
    add_interval(intervals,'pooled',est)
    add_interval(intervals,'shared_queue',measures(eval_queue(sum(per.values()))))
    for name in GROUPS:
        other=[parts[k]for k in GROUPS if k!=name]
        add_interval(intervals,'without_'+name,measures(combine(other)))
        ix=allgroups[name]
        delete=ix.sum(axis=0).to_numpy()-ix.to_numpy()
        cut=eval_queue(delete)
        q=measures({k:cut[k]+sum(s[k][0]for s in other) for k in cut})
        for j,sym in enumerate(ix.index):
            leave.append(dict(sample=name,symbol=sym,**{k:q[k][j] for k in
                ['n','gap_alerts','checks','equal_gain_alerts','equal_gain_loss100','cap_gain_alerts','cap_gain_loss100']}))
    # Restrict the evaluation to pay votes. Draw from the firms with at least one pay vote.
    z=x.query("split=='later' and kind=='PAY'")
    paid=eval_queue(summarize(clusters(z),draws,np.random.SeedSequence([SEED,66])))
    add_interval(intervals,'pay_only',measures(combine([paid,*[parts[k]for k in GROUPS[1:]]])))
    assert len(leave)==853 and all(v['equal_gain_loss100']>0 for v in leave)
    # Benchmarks without adapted later or reserve samples are reported as sensitivity only.
    add_interval(intervals,'outside_and_mid',measures(combine([parts['external'],parts['mid']])))
    check=sensitivity()
    if draws==10000:
        output({'review_pooled':roster,'review_pooled_intervals':intervals,'review_leave_firm':leave,'review_crossovers':check})
    print(pd.DataFrame(intervals).query("population=='pooled' and metric in ('target_loss100','equal_reached','equal_gain_alerts','equal_gain_coverage_pp','equal_loss100','equal_gain_loss100','equal_extra_decision_alerts','equal_gain_equal_flags_loss100','cap_gain_alerts','cap_gain_loss100')").round(5).to_string(index=False))
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--draws',type=int,default=10000)
    run(ap.parse_args().draws)

