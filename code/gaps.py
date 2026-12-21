"""How expensive is it to inspect abstentions? Real counts, hypothetical review productivity and values."""
from filings import D,DATA,lines
from decisions import WAGE,BUDGETS
from resample import draws,interval
from readout import NUM
from itertools import product
import numpy as np
import pandas as pd
import json
OUT=D/'analysis'

def load():
    raw=[]
    for base in [DATA,D/'external']:
        cases=lines(base/'items.jsonl');ev=json.loads((base/'evidence.json').read_bytes())
        for c in cases:
            passage=ev[c['task']]['full']
            raw.append({**{k:c[k] for k in ('task','meeting','date','kind','dissent','vote_url','vote_acc','rec','F','A','proxy_url')},
                        'tokens':len(passage.split()),'large_numbers':len(NUM.findall(passage))})
    d=pd.DataFrame(raw)
    df=pd.read_csv(OUT/'rule_items.csv').merge(d.drop(columns='kind'),on='task',how='left',validate='many_to_one')
    assert df.tokens.notna().all() and len(df)==len(d)*2
    return df
def price(n,counts,lam,mins,hour,success,harm,k):
    miss,false,correct1,correct0,miss0,false0=counts
    fneg=miss0-miss*success+correct1*harm
    fpos=false0-false*success+correct0*harm
    hours=mins*k/60
    dollars=hours*hour
    gain=lam*(miss0-fneg)+false0-fpos
    return dict(reviews=k,baseline_miss=miss0,baseline_fp=false0,miss=fneg,fp=fpos,weighted_reduction=gain,
                loss100=100*(lam*fneg+fpos+.1*k)/n,hours=hours,wages=dollars,
                breakeven_fp=dollars/gain if gain>0 else None,breakeven_miss=lam*dollars/gain if gain>0 else None)
def point(df,budget):
    n=len(df);unread=1-df.found.to_numpy();m=int(unread.sum());k=min(m,int(np.floor(n*budget+1e-10)))
    stats=[]
    for approach,w in [('gaps',unread*k/max(m,1)),('uniform',np.full(n,k/n))]:
        fn=df.fn.to_numpy();fp=df.fp.to_numpy()
        counts=((w*fn).sum(),(w*fp).sum(),(w*df.positive*(1-fp)).sum(),(w*(1-df.positive)*(1-fn)).sum(),fn.sum(),fp.sum())
        for q,h in [(1,0),(.9,0),(.8,0),(.9,.01),(.9,.05)]:
            stats.append(dict(queue=approach,cap=budget,n=n,empty=m,correction=q,harm=h,
                **price(n,counts,5,5,WAGE,q,h,k)))
    return stats

def intervals(df,budget=.1):
    """Compare at the same number of checks within every company resample."""
    z=df.sort_values('task',ignore_index=True);n=len(z)
    w=np.vstack((np.ones((1,n),dtype='int16'),draws(z.symbol)));N=w.sum(1)
    loss=(5*z.fn+z.fp).to_numpy();missing=1-z.found.to_numpy()
    M=w@missing;B=w@loss;G=w@(loss*missing)
    k=np.minimum(M,np.floor(N*budget+1e-10))
    frac=k/np.maximum(M,1)
    uniform=B*(1-k/N)+.1*k
    gaps=B-G*frac+.1*k
    total_alerts=w@z.actual.to_numpy()
    y=w@(z.actual.to_numpy()*missing)
    g0=100*(B-gaps)/N
    mult={
        'missing_pct':100*M/N,'alert_rate_missing':100*y/np.where(M>0,M,np.nan),
        'alerts_omitted_pct':100*y/np.where(total_alerts>0,total_alerts,np.nan),
        'checks':k,'all_gaps_fit':(k==M).astype(float),'before':100*B/N,
        'uniform':100*uniform/N,'gaps':100*gaps/N,'uniform_minus_gaps':100*(uniform-gaps)/N,
        'before_minus_gaps':g0,'before_minus_uniform':100*(B-uniform)/N,
        'all_gaps_gain100':100*(G-.1*M)/N,'all_gaps_loss100':100*(B-G+.1*M)/N,
        'review_all_loss100':np.full(len(G),10.),
    }
    return [dict(metric=name,cap=budget,estimate=val[0],lo=interval(val[1:])[0],hi=interval(val[1:])[1],
                 count=int(np.isfinite(val[1:]).sum())) for name,val in mult.items()]
def main():
    df=load()
    df.to_csv(OUT/'audit_inventory.csv',index=False)
    prices=[];ci=[];work=[];concentration=[];byyear=[]
    for (cohort,p),x in df.groupby(['split','policy']):
        tag=dict(cohort=cohort,policy=p)
        for budget in BUDGETS:
            prices.extend([{**tag,**r} for r in point(x,budget)])
        ci.extend([{**tag,**r} for r in intervals(x)])
        for a,b in [('all',x),('unresolved',x[x.found==0]),('recovered',x[x.found==1])]:
            k=len(b);Meet=b.drop_duplicates('meeting');m=len(Meet)
            for time,wage in product([2,5,10],[WAGE/2,WAGE,WAGE*2]):
                hours=k*time/60.
                work.append(dict(**tag,selection=a,n=k,meetings=m,firms=b.symbol.nunique(),alerts=int(b.actual.sum()),
                   affected_issuers=b[b.actual==1].symbol.nunique(),count_tokens=Meet.tokens.sum(),numeric_tokens=Meet.large_numbers.sum(),
                   minutes=time,wage=wage,hours=hours,cost=hours*wage,batched_minutes=2*m+3*k,batched_cost=(2*m+3*k)*wage/60,
                   price_miss=hours*wage/b.actual.sum() if a=='unresolved' and b.actual.sum() else None))
        for q,sub in x.groupby(pd.PeriodIndex(pd.to_datetime(x.date),freq='Q')):
            for rule in ['fixed_group','all_unresolved']:
                r=point(sub,.1 if rule=='fixed_group' else 1.)[0]
                byyear.append(dict(**tag,quarter=str(q),rule=rule,**r))
        for s in sorted(x.symbol.unique()):
            b=x[x.symbol!=s]
            r=point(b,.10)[0]
            concentration.append(dict(**tag,exclude=s,**r,improvement=100*(r['weighted_reduction']-.1*r['reviews'])/r['n']))
    for name,v in [('gap_costs',prices),('gap_intervals',ci),('gap_work',work),('gap_exclusions',concentration),('gap_quarter',byyear)]:
        pd.DataFrame(v).to_csv(OUT/(name+'.csv'),index=False,float_format='%.12g')
    print(pd.DataFrame(ci).query("policy=='loose' and cohort=='later'").round(3).to_string(index=False))
    print(pd.DataFrame(prices).query("policy=='loose' and queue=='gaps' and cap==.10 and correction==1").round(3).to_string(index=False))
if __name__=='__main__':main()
