"""Post hoc proposal-type breakdown. Exclude all earlier/development tasks and all probes.
Increasingly strict cutoffs only apply to the recounted integers. All direct calls requested 30%.
"""
from filings import D,DATA,lines
from features import check
from generate import PROV
from resample import draws,interval
import numpy as np
import pandas as pd
A=D/'analysis'
def recalc(f,a,rec,cut):
    if f is None or a is None or f+a<=0:return 0
    return int(10*(a if rec=='FOR' else f)>cut*(f+a))
def run():
    truth={g['task']:g for p in (DATA,D/'external',D/'reserve',D/'mid') for g in lines(p/'items.jsonl') if g['split']!='earlier'}
    assert len(truth)==1318
    answers={m:{e['task']:e for folder in ('predictions','external','reserve','mid') for e in check(folder,m)
                  if e['condition']=='full' and e['task']in truth}for m in PROV}
    assert all(set(a)==set(truth) for a in answers.values())
    results=[];items=[]
    for kind in ('PAY','SH'):
        tt=sorted(k for k,g in truth.items()if g['kind']==kind)
        ids=[truth[k]['symbol']for k in tt]
        n=len(tt);w=draws(ids);sizes=w.sum(1)
        assert n==(1115 if kind=='PAY'else 203)
        for m,records in answers.items():
            for t in [2,3,4,5]:
                matrix=[]
                for k in tt:
                    x=truth[k];a=records[k];b=x['rec'];f,v=a['for_votes'],a['against_votes']
                    z=int(a['alert']=='YES')
                    valid=f is not None and v is not None and f+v>0
                    direct=z if t==3 else None
                    y=recalc(x['F'],x['A'],b,t);r=recalc(f,v,b,t)
                    if t==3:assert y==x['alert']
                    item=dict(task=k,symbol=x['symbol'],cohort=x['split'],kind=kind,model=m,threshold=t/10,
                              truth=y,resolved=int(valid),recount=r,direct=direct,
                              exact=int((f,v)==(x['F'],x['A'])),alert_on_wrong_count=int(y and valid and (f,v)!=(x['F'],x['A'])))
                    items.append(item);matrix.append(item)
                df=pd.DataFrame(matrix)
                result=dict(model=m,kind=kind,threshold=t/10,n=n,issuers=len(set(ids)),positives=df.truth.sum(),
                            pairs=df.resolved.sum(),exact=df.exact.sum(),alerts_with_inexact_pair=df.alert_on_wrong_count.sum())
                y=df.truth.to_numpy();loss={}
                for name in (['direct','recount'] if t==3 else ['recount']):
                    h=df[name].to_numpy()
                    fn=(1-h)*y;fp=h*(1-y)
                    loss[name]=5*fn+fp
                    result[name+'_miss']=fn.sum();result[name+'_false']=fp.sum()
                    result[name+'_loss100']=loss[name].mean()*100
                if t==3:
                    delta=loss['direct']-loss['recount']
                    lo,hi=interval(100*(w@delta)/sizes)
                    result.update(gain=delta.mean()*100,lo=lo,hi=hi)
                results.append(result)
    r=pd.DataFrame(results);v=pd.DataFrame(items)
    assert len(v)==1318*12 and len(r)==24
    r.to_csv(A/'proposal_type_transfer.csv',index=False,float_format='%.14g')
    v.to_csv(A/'proposal_type_items.csv',index=False,float_format='%.14g')
    print(r.query('threshold==.30').round(4).to_string(index=False))
if __name__=='__main__':run()
