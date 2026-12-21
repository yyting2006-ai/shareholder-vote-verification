"""Decision-level and portfolio loss. Review is a priced scenario with observable workload."""
from pathlib import Path
import json,hashlib,itertools,math
import pandas as pd
import numpy as np
from sklearn.linear_model import LogisticRegression

D=Path(__file__).resolve().parents[1];OUT=D/'analysis'
MODELS=['qwen','phi','llama']
BUDGETS=[0,.02,.05,.10,.15,.2,.25,.5,1.]
SCREENS=['direct','reported','literal','agreed','anchor','loose','rescue','union','always','never']
PRIORITIES=['risk','uniform','empty','conflict','oracle']
WAGE=49.40
def numerical(h,threshold=.30):
    """Map rates to categories before applying the default. 0, 1, NaN."""
    x=h.copy()
    for stem in ('reported','literal','agreed','anchor','loose','rescue'):
        z=x[stem+'_rate']
        x[stem]=(z>threshold).astype(float).where(z.notna())
    # Source first, with a count pair present in the document as fallback.
    x['union']=x.loose.fillna(x.literal)
    x['always']=1.;x['never']=0.
    x['target']=(x.dissent>threshold).astype(int)
    return x
def risk_features(x,standalone=False):
    """Operational fields only. No gold spans, filing dates, prices, or issuer indicators."""
    z={'shareholder':(x.kind=='SH').astype(int),'many_rows':np.log1p(x.numeric_rows)}
    for f in (['anchor','loose'] if standalone else ['direct','reported','literal','anchor','loose']):
        z[f+'_yes']=(x[f]==1).astype(int)
        z[f+'_empty']=x[f].isna().astype(int)
    if not standalone:
        z.update(counter=(x.winner_prior==0).astype(int),pair_match=(x.bound_match==True).astype(int),
                 pair_absent=(x.pair_seen!=True).astype(int),alert_discordance=(x.direct.fillna(-1)!=x.reported.fillna(-1)).astype(int))
    return pd.DataFrame(z,index=x.index).astype(float)
def train(early,test,standalone=False):
    tr=risk_features(early,standalone);te=risk_features(test,standalone)
    est=LogisticRegression(C=1.,solver='lbfgs',max_iter=1500,tol=1e-9).fit(tr,early.target)
    ph=est.predict_proba(te)[:,1]
    return ph,dict(zip(['intercept',*tr.columns],map(float,[est.intercept_[0],*est.coef_[0]])))
def group_fold(s,k=5):
    return int(hashlib.sha256(('issuer:'+s).encode()).hexdigest()[:12],16)%k
def heldout(early,test,standalone=False):
    probs=pd.Series(index=test.index,dtype=float)
    for k in sorted(set(test.symbol.map(group_fold))):
        tr=early.loc[early.symbol.map(group_fold)!=k]
        va=test.loc[test.symbol.map(group_fold)==k]
        assert set(tr.symbol).isdisjoint(set(va.symbol))
        probs.loc[va.index]=train(tr,va,standalone)[0]
    assert probs.notna().all()
    return probs.to_numpy()
def signals(x,policy,prob,lam=5.,default=0):
    a=x[policy].fillna(default).astype(int).to_numpy()
    y=x.target.astype(int).to_numpy()
    estimate=np.where(a==1,1-prob,lam*prob)
    fn=(1-a)*y;fp=a*(1-y)
    return dict(answer=a,y=y,loss=fn*lam+fp,risk=estimate,fp=fp,fn=fn,
           correct=1-fn-fp,empty=x[policy].isna().to_numpy(dtype=float),
           conflict=(x.direct.fillna(-1)!=x.anchor.fillna(-1)).to_numpy(dtype=float))
def rank(s,method,cap,cost=.1):
    if method=='risk': return s['risk']
    if method=='empty':return s['empty']
    if method=='conflict':return s['conflict']
    if method=='uniform':return np.zeros(len(s['y']))
    if method=='oracle':return s['loss']
    raise ValueError(method)
def weights(priority,k):
    """Fractional weights compute the exact expected result of random tie-breaking."""
    if k==0:return np.zeros(len(priority))
    if k==len(priority):return np.ones(len(priority))
    cutoff=np.partition(priority,-k)[-k];above=priority>cutoff;at=priority==cutoff
    return above+at*((k-int(above.sum()))/at.sum())
def replay(s,method,cap,lam=5.,cost=.1,success=1.,harm=0.,stop=False):
    n=len(s['y']);k=math.floor((cap+1e-10)*n)
    prior=rank(s,method,cap,cost)
    if stop:
        assert method=='risk'
        k=min(k,int((prior*success>cost).sum()))
    w=weights(prior,k)
    # A correct answer can be overturned only in the explicit harm scenario.
    fn=s['fn']*(1-w*success)+s['y']*s['correct']*w*harm
    fp=s['fp']*(1-w*success)+(1-s['y'])*s['correct']*w*harm
    losses=lam*fn+fp+cost*w
    return dict(n=n,n_true=int(sum(s['y'])),reviews=k,review_pct=100*k/n,missed=float(fn.sum()),false_alerts=float(fp.sum()),
                loss100=100*losses.mean(),miss100=100*fn.mean(),fp100=100*fp.mean(),expected_corrected=success*float(np.dot(w,s['fn']+s['fp'])),
                workload_h_5m=k*5/60,labor_usd_5m=k*5/60*WAGE)
def describe(x,p):
    t=x[p];g=x.target;keep=t.notna()
    n=len(x);m=int(keep.sum());n1=int(g.sum());n0=n-n1
    fp=int(((t==1)&(g==0)).sum());fn=int(((t==0)&(g==1)).sum())
    ret1=int((keep&(g==1)).sum());ret0=m-ret1
    z=dict(n=n,positives=n1,retained=m,retained_alerts=ret1,retained_other=ret0,fp_retained=fp,fn_retained=fn,
           coverage=m/n,true_fraction=n1/n,retention_y=ret1/n1 if n1 else np.nan,retention_n=ret0/n0 if n0 else np.nan,
           missed_silent=n1-ret1+fn,false_silent=fp,loss100=100*(5*(n1-ret1+fn)+fp)/n)
    if m:
        z.update(precision_retained=1-(fn+fp)/m,selection=ret1/m-n1/n,classification=(fp-fn)/m,observed=(ret1+fp-fn)/m)
        z['bias']=z['observed']-z['true_fraction']
        assert np.isclose(z['selection']+z['classification'],z['bias'])
    return z
def run(allx):
    portfolio=[];curves=[];pred=[];coefs=[];sensitivity=[];quarter=[];work=[]
    for model,allrows in allx.groupby('model'):
        for threshold in [.2,.3,.4,.5]:
            raw=numerical(allrows,threshold)
            early=raw[raw.split=='earlier'];test=raw[raw.split=='later'].copy()
            assert early.year.max()<test.year.min()
            probs={}
            for standalone in (False,True):
                ph,c=train(early,test,standalone)
                probs[standalone]=ph
                coefs.append(dict(model=model,rules_only=standalone,cut=threshold,**c))
                if threshold==.3:
                    test['p_rules' if standalone else 'p_all']=ph
                    test['p_new_rules' if standalone else 'p_new_all']=heldout(early,test,standalone)
            if threshold==.3:
                pred.append(test)
                for sp,x in [('all',raw),('earlier',early),('later',test)]+[(str(y),g) for y,g in raw.groupby('year')]+[('later_'+k,g) for k,g in test.groupby('kind')]:
                    for p in SCREENS:portfolio.append(dict(model=model,era=sp,policy=p,**describe(x,p)))
            for p in SCREENS:
                if threshold!=.3 and (p=='direct' or p=='rescue' or p=='union'):continue
                standalone=p in ('anchor','loose','always','never')
                ps=probs[standalone]
                if threshold==.3:
                    s=signals(test,p,ps)
                    for m in PRIORITIES:
                        if standalone and m=='conflict':continue
                        for b in BUDGETS:
                            curves.append(dict(model=model,policy=p,queue=m,cap=b,**replay(s,m,b)))
                    for g,use in [('company_holdout',test['p_new_rules' if standalone else 'p_new_all'].values),('time',ps)]:
                        s=signals(test,p,use)
                        for b in BUDGETS:
                            for stop in (False,True):
                                quarter.append(dict(model=model,policy=p,validation=g,stop=stop,cap=b,**replay(s,'risk',b,stop=stop)))
                    for label,block in test.groupby(pd.PeriodIndex(pd.to_datetime(test.date) if 'date' in test else pd.to_datetime(test.meeting.str[-10:]),freq='Q')):
                        s=signals(block,p,block['p_rules' if standalone else 'p_all'].values)
                        for m in ['risk','uniform','empty']:
                            quarter.append(dict(model=model,policy=p,validation=str(label),stop=False,cap=.10,queue=m,**replay(s,m,.1)))
                for lam in [1,2,5,10,20]:
                    for default in [0,1]:
                        s=signals(test,p,ps,lam,default)
                        for b in [0,.05,.10,.20]:
                            for m in (['risk'] if not b else ['risk','empty','uniform']):
                                for success,harm in [(1.,0),(.9,0),(.8,0),(.9,.01),(.9,.05)]:
                                    if (b==0 or threshold!=.3 or lam!=5 or default!=0) and success!=1:continue
                                    w=replay(s,m,b,lam=lam,success=success,harm=harm)
                                    sensitivity.append(dict(model=model,cut=threshold,policy=p,queue=m,cap=b,ratio=lam,
                                          unresolved_default=default,correction=success,harm=harm,**w))
    test=pd.concat(pred,ignore_index=True)
    n=test.task.nunique()
    for cap in BUDGETS:
        k=math.floor((cap+1e-10)*n)
        for mins,hour in itertools.product([2,5,10],[WAGE/2,WAGE,2*WAGE]):
            work.append(dict(population=n,cap=cap,reviews=k,minutes_per_item=mins,wage=hour,hours=k*mins/60,
                               cost=k*mins*hour/60,full_cost=n*mins*hour/60,saved_vs_full=(n-k)*mins*hour/60))
    for name,rows in [('portfolio',portfolio),('curves',curves),('coefficients',coefs),('cost_sensitivity',sensitivity),
                      ('validation',quarter),('workload',work),('policy_inputs',test)]:
        pd.DataFrame(rows).to_csv(OUT/(name+'.csv'),index=False,float_format='%.12g')
if __name__=='__main__':
    run(pd.read_csv(OUT/'filings.csv'))
