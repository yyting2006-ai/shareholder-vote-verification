"""Issuer resampling with repeated estimation. Uses archived features and responses only.
Run on the supplied numerical archive. Small --draws values are previews and write no tables.
"""
from pathlib import Path
import os
for var in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_MAX_THREADS','BLIS_NUM_THREADS'):
    os.environ[var]='1'
import argparse,time,sys,warnings
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits
from decisions import numerical,risk_features,signals,replay
ROOT=Path(__file__).resolve().parents[1]
A=ROOT/'analysis'
MODELS=('qwen','phi','llama')
SCREENS=('direct','reported','literal','agreed','rescue','union')
SEED=20261221
def interval(v):
    return list(map(float,np.percentile(np.asarray(v),[2.5,97.5])))
def fit(x,y,z,w=None):
    m=LogisticRegression(C=1.,solver='lbfgs',max_iter=1500,tol=1e-9)
    with warnings.catch_warnings():
        warnings.simplefilter('error',ConvergenceWarning)
        m.fit(x,y,sample_weight=w)
    return m.predict_proba(z)[:,1]
def allocations(a,e,p,w):
    """Expected saved loss per 100, including fractional allocations to boundary ties.
    a, e: screens by observations, w: integer multiplicities of later observations.
    """
    n=w.sum();k=n//10
    assert n>0
    base=e@w
    if k==0:return np.zeros(len(a)),100*base/n
    scores=np.where(a==1,1-p,5*p)
    order=np.argsort(-scores,kind='stable',axis=1)
    cumulative=w[order].cumsum(axis=1)
    ix=np.argmax(cumulative>=k,axis=1)
    j=np.arange(len(a))
    cutoff=scores[j,order[j,ix]][:,None]
    above,at=scores>cutoff,scores==cutoff
    free=k-above@w
    frac=free/(at@w)
    assert ((frac>=0)&(frac<=1)).all()
    inspected=above+frac[:,None]*at
    assert np.allclose(inspected@w,k)
    prevented=(inspected*e)@w
    uniform=base*k/n
    return 100*(prevented-uniform)/n,100*(base-prevented+.1*k)/n
def exercise(model,draws,progress):
    f=pd.read_csv(A/'filings.csv')
    sub=numerical(f[f.model.eq(model)]).reset_index(drop=True)
    early=sub.loc[sub.split.eq('earlier')].copy()
    later=sub.loc[sub.split.eq('later')].copy()
    assert len(early)==684 and early.target.sum()==155 and len(later)==375 and later.target.sum()==48
    assert early.year.max()<later.year.min()
    ids=sorted(set(sub.symbol))
    assert len(ids)==94
    i0=np.searchsorted(ids,early.symbol.to_numpy())
    i1=np.searchsorted(ids,later.symbol.to_numpy())
    assert len(set(i0))==90 and len(set(i1))==92
    X=np.ascontiguousarray(risk_features(early),dtype=float)
    Z=np.ascontiguousarray(risk_features(later),dtype=float)
    y=early.target.to_numpy(int); target=later.target.to_numpy(int)
    p=fit(X,y,Z)
    original=pd.read_csv(A/'policy_inputs.csv')
    original=original[original.model.eq(model)]
    assert original.task.to_list()==later.task.to_list()
    err=np.max(np.abs(original.p_all.to_numpy()-p))
    assert err<1e-7,err
    scaler=StandardScaler().fit(X)
    ps=fit(scaler.transform(X),y,scaler.transform(Z))
    a=np.array([later[k].fillna(0).to_numpy(int) for k in SCREENS])
    e=5*target*(1-a)+(1-target)*a
    one=np.ones(len(later),dtype=np.int64)
    point,ranked=allocations(a,e,p,one)
    std,ranked_std=allocations(a,e,ps,one)
    published=pd.read_csv(A/'loss_intervals.csv')
    published=published[published.model.eq(model)].set_index(['lhs','rhs'])
    for j,policy in enumerate(SCREENS):
        quoted=published.loc[(policy+'.uniform',policy+'.risk')]
        assert abs(point[j]-quoted.value)<1e-8,(model,policy,point[j],quoted.value)
        for pred,actual,loss in [(p,point,ranked),(ps,std,ranked_std)]:
            s=signals(later,policy,pred)
            r=replay(s,'risk',.1)['loss100']
            u=replay(s,'uniform',.1)['loss100']
            assert np.allclose([actual[j],loss[j]],[u-r,r])
    rng=np.random.default_rng(SEED)
    weights=rng.multinomial(len(ids),np.ones(len(ids))/len(ids),size=draws)
    refit=[];frozen=[];counts=[];drops=0
    for i,mult in enumerate(weights):
        train=mult[i0]; test=mult[i1]
        if test.sum()==0 or len(np.unique(y[train>0]))!=2:
            drops+=1;continue
        ph=fit(X,y,Z,train)
        refit.append(allocations(a,e,ph,test)[0])
        frozen.append(allocations(a,e,p,test)[0])
        counts.append([train.sum(),test.sum(),train@y,test@target])
        if i<3:
            # Compare compressed bootstrap multiplicities with literal issuer replication.
            whole=np.repeat(np.arange(len(X)),train)
            check=fit(X[whole],y[whole],Z)
            assert np.max(abs(ph-check))<3e-6
            rep=later.iloc[np.repeat(np.arange(len(Z)),test)].reset_index(drop=True)
            for j,policy in enumerate(SCREENS):
                q=signals(rep,policy,np.repeat(ph,test))
                actual=replay(q,'uniform',.1)['loss100']-replay(q,'risk',.1)['loss100']
                assert abs(actual-refit[-1][j])<1e-7
        if progress and (i+1)%2000==0:print(model,i+1,'joint issuer draws',flush=True)
    gain=np.array(refit);fixed=np.array(frozen)
    rows=[]
    for j,policy in enumerate(SCREENS):
        diff=gain[:,j]-fixed[:,j]
        q=published.loc[(policy+'.uniform',policy+'.risk')]
        rows.append(dict(model=model,screen=policy,point=point[j],original_lo=q.lo,original_hi=q.hi,
           standardized=std[j],std_minus_original=std[j]-point[j],ranked_loss=ranked[j],standardized_loss=ranked_std[j],
           joint_fixed_lo=interval(fixed[:,j])[0],joint_fixed_hi=interval(fixed[:,j])[1],
           joint_refit_lo=interval(gain[:,j])[0],joint_refit_hi=interval(gain[:,j])[1],
           refit_change_lo=interval(diff)[0],refit_change_hi=interval(diff)[1],
           refit_mean=float(gain[:,j].mean()),refit_nonpositive=int(np.sum(gain[:,j]<=0)),
           archived_max_deviation=err,n_issuers=len(ids),shared_issuers=len(set(i0)&set(i1)),
           iterations=draws,retained=len(gain),degenerate=drops,seed=SEED))
    cal=[]
    for sample,file in [('later','policy_inputs'),('mid','mid_scored')]:
        frame=pd.read_csv(A/(file+'.csv'))
        frame=frame[frame.model.eq(model)].copy()
        assert frame.task.is_unique
        z0=np.ascontiguousarray(risk_features(frame),dtype=float)
        prog=fit(X,y,z0)
        assert np.max(abs(frame.p_all.to_numpy()-prog))<1e-7
        rate=frame.target.mean()
        brier=np.mean((prog-frame.target.to_numpy())**2)
        cal.append(dict(model=model,sample=sample,n=len(frame),alerts=int(frame.target.sum()),observed=rate,
                 mean_predicted=prog.mean(),signed_difference_pp=100*(prog.mean()-rate),brier=brier))
    return rows,cal
def one(job):
    with threadpool_limits(limits=1):return exercise(*job)
def run(draws=10000,jobs=1):
    if not __debug__:raise RuntimeError('Run with assertions enabled')
    assert 3<=draws<=10000 and jobs>0
    todo=[(m,draws,draws>=2000)for m in MODELS]
    start=time.perf_counter()
    if jobs>1:
        with ProcessPoolExecutor(max_workers=min(jobs,len(MODELS)))as pool:
            tables=list(pool.map(one,todo))
    else:tables=[one(i)for i in todo]
    out=pd.DataFrame([r for x,_ in tables for r in x])
    cal=pd.DataFrame([r for _,y in tables for r in y])
    assert len(out)==18 and len(cal)==6
    if draws==10000:
        for key,t in [('review_refit',out),('review_calibration',cal)]:
            t.to_csv(A/(key+'.csv'),index=False,float_format='%.12g',lineterminator='\n')
    print(out[out.screen.eq('direct')][['model','point','standardized','joint_refit_lo','joint_refit_hi','degenerate']].round(4).to_string(index=False))
    print('Completed',draws,'draws per model in',round(time.perf_counter()-start,1),'s',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--draws',type=int,default=10000)
    p.add_argument('--jobs',type=int,default=1)
    args=p.parse_args()
    run(args.draws,args.jobs)

