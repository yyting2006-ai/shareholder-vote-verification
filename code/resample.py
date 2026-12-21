"""Paired cluster intervals. One draw per issuer, carrying entire portfolios.
Ties in review priority are integrated out, including within bootstrap samples.
"""
import numpy as np
import pandas as pd
from decisions import OUT,signals,rank,numerical,SCREENS,replay,weights
def draws(issuers,n=10000,seed=20261217):
    companies,inv=np.unique(issuers,return_inverse=True)
    rng=np.random.default_rng(seed);k=len(companies)
    w=rng.multinomial(k,np.ones(k)/k,size=n)
    return w[:,inv].astype('int16')
def interval(y):
    y=np.array(y,float)
    # A policy returning every item has no missing-item prevalence, in any draw.
    # Keep the interval undefined rather than evaluating quantiles of an empty set.
    if not np.any(~np.isnan(y)):return (np.nan,np.nan)
    return tuple(np.nanpercentile(y,[2.5,97.5]))
def mean_ci(x,w):
    e=np.asarray(x,dtype=float)
    return [float(e.mean()),*interval((w@e)/w.sum(axis=1))]
def review_curve(w,s,method,b=.10,lam=5,cost=.10):
    pr=rank(s,method,b,cost)
    block=np.argsort(-pr,kind='stable')
    sorted_p=pr[block]
    idx=np.r_[0,1+np.flatnonzero(sorted_p[:-1]!=sorted_p[1:])]
    loss=s['loss'][block]
    r=[]
    for start in range(0,len(w),500):
        arr=w[start:start+500,block]
        ns=arr.sum(1)
        caps=np.floor(b*ns+1e-10)
        group_n=np.add.reduceat(arr,idx,axis=1)
        group_loss=np.add.reduceat(arr*loss,idx,axis=1)
        unspent=caps[:,None]-(np.cumsum(group_n,axis=1)-group_n)
        frac=np.maximum(0,np.minimum(1,unspent/np.maximum(1,group_n)))
        ev=(group_loss*(1-frac)).sum(1)+cost*caps
        r.append(ev*100/ns)
    return np.concatenate(r)
def summarize(test,w,model,label,allow):
    y=test.target.values.astype(int);n=len(y)
    params={}
    for p in allow:
        pvec=test.p_rules.values if p in ['loose','anchor','always','never'] else test.p_all.values
        s=signals(test,p,pvec)
        for m,b in [('none',0),('uniform',.1),('empty',.1),('risk',.1),('oracle',.1)]:
            val=replay(s,'uniform' if m=='none' else m,b)['loss100']
            samp=review_curve(w,s,'uniform' if m=='none' else m,b)
            params[p+'.'+m]=val,samp
    pairs=[('direct.none','reported.none'),('direct.none','anchor.none'),('direct.none','loose.none'),
           ('direct.none','rescue.none'),('direct.none','agreed.none'),('reported.none','literal.none'),
           ('rescue.none','loose.none'),('anchor.none','loose.none'),('loose.none','union.none'),
           ('direct.risk','rescue.risk'),('anchor.risk','rescue.risk'),('loose.risk','rescue.risk'),('loose.risk','union.risk')]
    for p in allow:
        pairs.extend([(p+'.none',p+'.risk'),(p+'.uniform',p+'.risk'),(p+'.empty',p+'.risk')])
    out=[]
    for k in params:
        val,samp=params[k]
        out.append([model,label,k,'',val,*interval(samp)])
    for a,b in pairs:
        if a not in params or b not in params:continue
        out.append([model,label,a,b,params[a][0]-params[b][0],*interval(params[a][1]-params[b][1])])
    return out
def risk_intervals(policy_inputs,prefix='',cohort='later',n=10000):
    rows=[]
    for model,x in policy_inputs.groupby('model'):
        x=x.sort_values('task').reset_index(drop=True)
        w=draws(x.symbol,n=n)
        rows.extend(summarize(x,w,model,cohort,['direct','reported','literal','agreed','anchor','loose','rescue','union']))
    pd.DataFrame(rows,columns=['model','cohort','lhs','rhs','value','lo','hi']).to_csv(OUT/(prefix+'loss_intervals.csv'),index=False)
def performance(df,n=10000):
    rows=[];sel=[];side=[]
    for model,mm in df.groupby('model'):
        for era,sub in [('all',mm),('later',mm[mm.split=='later']),('earlier',mm[mm.split=='earlier'])]:
            x=sub.pivot(index='task',columns='condition',values=['explicit','with_board','right','wrong','exact','correct_alert','donor_pair','any_counts'])
            meta=sub[sub.condition=='full'].set_index('task').reindex(x.index)
            cw=draws(meta.symbol,n=n)
            for key,cond,comp in [
                ('explicit','advice','blind'),('with_board','advice','blind'),('with_board','advice','flipped'),
                ('wrong','advice','blind'),('exact','focus','full'),('right','focus','full'),('wrong','focus','full'),
                ('correct_alert','focus','full'),('any_counts','advice','blind'),('explicit','sibling',None),
                ('donor_pair','sibling',None),('right','advice',None),('explicit','advice',None),('explicit','blind',None),
                ('with_board','advice',None),('exact','full',None),('right','full',None),('correct_alert','full',None)]:
                y=x[key,cond]-(x[key,comp] if comp else 0)
                ok=y.notna()
                if not ok.any():continue
                w=cw if ok.all() else draws(meta.symbol[ok],n=n)
                rows.append([model,era,key,cond,comp or '',ok.sum(),meta.symbol[ok].nunique(),*mean_ci(y[ok],w)])
            z=meta.counters.values==1
            for name,mask in [('counter',z),('with',~z),('all',np.ones(len(z),bool))]:
                if not sum(mask):continue
                aligned=(x['with_board','advice'].values==1)&(x['with_board','flipped'].values==0)&(x['explicit','flipped'].values==1)
                side.append([model,era,name,mask.sum(),sum(x['wrong','advice'].values[mask]),sum(x['with_board','advice'].values[mask]),
                             sum(aligned[mask]),*mean_ci(aligned[mask],draws(meta.symbol[mask],n=n))])
            full=numerical(meta);y=full.target.values
            for p in ['direct','reported','literal','agreed','anchor','loose','rescue','union']:
                resp=full[p];m=resp.notna().values.astype(float);m1=m*y
                if not max(m):continue
                observed=(resp.values==1).astype(float)
                wp=cw.sum(1);pr=(cw@y)/wp;kept=(cw@m);kept[kept==0]=np.nan
                true_in=(cw@m1)/kept;actual=(cw@observed)/kept
                for stat,val,samp in [('retention',m.mean(),kept/wp),('selection',m1.sum()/m.sum()-y.mean(),true_in-pr),
                                      ('classification',(observed-m1).sum()/m.sum(),actual-true_in),
                                      ('bias',observed.sum()/m.sum()-y.mean(),actual-pr)]:
                    sel.append([model,era,p,stat,val,*interval(samp)])
    pd.DataFrame(rows,columns=['model','era','metric','arm','ref','n','firms','estimate','lo','hi']).to_csv(OUT/'contrasts.csv',index=False)
    pd.DataFrame(sel,columns=['model','era','policy','stat','estimate','lo','hi']).to_csv(OUT/'selection_intervals.csv',index=False)
    pd.DataFrame(side,columns=['model','era','type','n','wrong','with_advice','obey_both','tracking','lo','hi']).to_csv(OUT/'cue_tracking.csv',index=False)
if __name__=='__main__':
    performance(pd.read_csv(OUT/'scored.csv'))
    risk_intervals(pd.read_csv(OUT/'policy_inputs.csv'))
