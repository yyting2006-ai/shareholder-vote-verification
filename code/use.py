"""Exploratory governance checks with a fixed number of follow-up slots and common voting weights.
No forward outcome is available for ranking. See protocol/use.md. Currency is not an outcome.
"""
from decimal import Decimal
from collections import defaultdict
from filings import D,DATA,records,writecsv
from resample import draws,interval
from decisions import weights
import numpy as np
import pandas as pd
A=D/'analysis'
def stats(v):
    lo,hi=interval(v[1:])
    return v[0],lo,hi
def ratio(x,y):
    return np.asarray(x)/np.where(np.asarray(y)==0,np.nan,y)
def calendar(sel,annual,outcome,mat,cap):
    """Expected number of later alerts in the selected subset of the resampled portfolio.
    All repeated copies and tied priorities enter the same lottery at the budget boundary.
    """
    n=len(mat)
    seats=np.zeros(n,dtype=int);caught=np.zeros(n);outs=[]
    for yr in np.unique(annual):
        group=np.where(annual==yr)[0]
        v=sel[group];y=outcome[group]
        m=mat[:,group];nt=m.sum(axis=1)
        b=np.floor(cap*nt+1e-9).astype(int);seats+=b
        if np.isin(v,[0,1]).all():
            nc=m@v;first=m@(v*y);last=m@((1-v)*y)
            q=first*np.minimum(b,nc)/np.maximum(1,nc)+last*np.maximum(0,b-nc)/np.maximum(1,nt-nc)
        else:
            ix=np.argsort(-v,kind='stable')
            cuts=np.r_[0,1+np.flatnonzero(np.diff(v[ix]))]
            ng=np.add.reduceat(m[:,ix],cuts,axis=1)
            tg=np.add.reduceat(m[:,ix]*y[ix],cuts,axis=1)
            remaining=b[:,None]-np.cumsum(ng,axis=1)+ng
            q=(tg*np.maximum(0,np.minimum(1,remaining/np.maximum(ng,1)))).sum(axis=1)
        exact=weights(v,int(b[0]))
        assert abs(exact@y-q[0])<1e-10
        assert np.all(q+1e-12>=0) and np.all(q<=b+1e-10)
        caught+=q
        outs.append(dict(year=int(yr),eligible=len(v),places=b[0],following_alerts=y.sum(),expected_alerts=q[0]))
    return caught,seats,outs
def watchlist():
    nextyear=pd.read_csv(DATA/'followup.csv').dropna(subset=['future_alert']).sort_values('task').reset_index(drop=True)
    now=pd.read_csv(DATA/'items.csv').set_index('task')
    u=now.loc[nextyear.task].reset_index()
    assert len(u)==306 and (u.kind=='PAY').all() and u.task.is_unique
    assert (u.symbol==nextyear.symbol).all() and (u.year==nextyear.year).all()
    later=now.loc[nextyear.future_pay_task].reset_index()
    assert (u.symbol==later.symbol).all() and (later.year==u.year+1).all()
    assert np.array_equal(later.alert,nextyear.future_alert)
    assert (u.vote_date<later.date).all()
    y=nextyear.future_alert.to_numpy(int)
    w=np.vstack([np.ones(len(u),dtype=np.int16),draws(u.symbol)])
    rows=[];tests=[];byyear=[];roster=[]
    z=pd.read_csv(A/'set_items.csv').query('kind=="PAY"')
    for cut in [.2,.3,.4,.5]:
        methods=dict(uniform=np.zeros(len(u),int),majority=u.dissent.gt(.5).to_numpy(int),
                     current_flag=u.dissent.gt(cut).to_numpy(int),current_share=u.dissent.to_numpy())
        effort={k:np.zeros(len(u),int) for k in methods}
        for p in ['unique','set','nearest']:
            f=z[(z.cut==cut)&(z.policy==p)].set_index('task').loc[u.task].reset_index()
            assert (f['actual']==methods['current_flag']).all()
            methods[p+'_raw']=f.action.fillna(0).to_numpy(int)
            methods[p+'_checked']=f.action.fillna(f.actual).to_numpy(int)
            effort[p+'_checked']=f.action.isna().to_numpy(int)
            effort[p+'_raw']=np.zeros(len(u),int)
        annual=u.year.to_numpy(int)
        for cap in [.05,.10,.20]:
            results={}
            for nm,priority in methods.items():
                key=dict(cut=cut,capacity=cap,policy=nm)
                a,b,parts=calendar(priority,annual,y,w,cap)
                results[nm]=a;tot=w@y
                byyear.extend([dict(**key,**r) for r in parts])
                e,lo,hi=stats(100*ratio(a,tot));prec,pl,ph=stats(100*ratio(a,b))
                rows.append(dict(**key,n=len(u),firms=u.symbol.nunique(),checks=effort[nm].sum(),places=b[0],subsequent=y.sum(),
                        expected=a[0],capture=e,lo=lo,hi=hi,precision=prec,precision_lo=pl,precision_hi=ph))
                if cut==.3 and cap==.1:
                    for yr in np.unique(annual):
                        ind=np.flatnonzero(annual==yr)
                        incl=weights(priority[ind],int(np.floor(cap*len(ind)+1e-9)))
                        for idx,wt in zip(ind,incl):
                            roster.append(dict(policy=nm,task=u.task[idx],followup=later.task[idx],score=priority[idx],
                                selection_probability=wt,subsequent=y[idx],verification_required=effort[nm][idx]))
            for k,x in results.items():
                for ref in ['uniform','majority','current_share','current_flag']:
                    if ref==k:continue
                    e,lo,hi=stats(100*ratio(x-results[ref],tot))
                    p,pl,ph=stats(100*ratio(x-results[ref],b))
                    tests.append(dict(cut=cut,capacity=cap,lhs=k,rhs=ref,diff_capture=e,lo=lo,hi=hi,
                                   diff_precision=p,precision_lo=pl,precision_hi=ph))
    for title,vals in [('watchlist',rows),('watchlist_year',byyear),('watchlist_contrasts',tests),('watchlist_assignments',roster)]:
        pd.DataFrame(vals).to_csv(A/(title+'.csv'),index=False,float_format='%.14g')
    print(pd.DataFrame(rows).query('cut==.3 and capacity==.1').iloc[:,:12].round(2).to_string(index=False))
    print(pd.DataFrame(tests).query('cut==.3 and capacity==.1 and lhs=="set_checked"').round(2).to_string(index=False))
def remove_funds():
    # Match by original proposal only, using exact decimal shares for votes with clear direction.
    dirs=defaultdict(lambda:defaultdict(Decimal))
    for v in records(D/'funds/directions.csv'):
        mark=v['alignment'];qty=Decimal(v['shares'])
        if mark in ('FOR','AGAINST') and v['how'] in ('FOR','AGAINST') and qty>0:dirs[v['task']][mark]+=qty
    now={r['task']:r for path in [DATA,D/'external'] for r in records(path/'items.csv')}
    rows=[]
    for x in records(A/'fund_proposals.csv'):
        if int(x['opposes_k'])<3:continue
        u=x['task'];g=now[u]
        pos,neg=(int(g['F']),int(g['A'])) if g['rec']=='FOR' else (int(g['A']),int(g['F']))
        yes,no=dirs[u]['FOR'],dirs[u]['AGAINST']
        a=pos-yes;b=neg-no
        valid=min(a,b)>=0 and a+b>0
        corrected=int(10*b>3*(a+b)) if valid else None
        orig=int(g['alert'])
        rows.append(dict(task=u,symbol=g['symbol'],kind=g['kind'],alert=orig,any_opposition=int(float(x['opposes_n'])>0),
                 support=pos,oppose=neg,support_funds=yes,oppose_funds=no,valid=int(valid),out_share=(b/(a+b) if valid else None),
                 out_alert=corrected,unchanged=int(valid and orig==corrected)))
    assert len(rows)==508
    writecsv(A/'fund_subtraction.csv',rows)
    z=pd.DataFrame(rows)
    rates=[]
    for p in ['original','adjusted','unchanged']:
        part=z if p=='original' else z[z.valid==1] if p=='adjusted' else z[z.unchanged==1]
        for kind,r in [('all',part)]+list(part.groupby('kind')):
            w=np.vstack([np.ones(len(r),dtype=np.int16),draws(r.symbol)])
            v=(r.alert if p=='original' else r.out_alert).to_numpy(int)
            marker=r.any_opposition.to_numpy(int)
            m1=w@v;n1=w@(v*marker);m0=w@(1-v);n0=w@((1-v)*marker)
            point,lo,hi=stats(100*(ratio(n1,m1)-ratio(n0,m0)))
            rates.append(dict(policy=p,kind=kind,n=len(r),issuers=r.symbol.nunique(),alert=m1[0],o1=n1[0],other=m0[0],o0=n0[0],gap_pp=point,lo=lo,hi=hi))
    pd.DataFrame(rates).to_csv(A/'fund_subtraction_summary.csv',index=False,float_format='%.14g')
    print(pd.DataFrame(rates).query('kind=="all"').round(2).to_string(index=False))
if __name__=='__main__':
    watchlist()
    remove_funds()
