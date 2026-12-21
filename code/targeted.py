"""Secondary replay. Query a model on a subset of the observed full-passage requests.
Routing uses only the common-action output on a proposal and the fixed 30% cutoff.
The decision from a requested recount replaces the rule, even when it is positive.
A missing recount gets no follow-up under the same default as the main comparison.
"""
import numpy as np
import pandas as pd
from filings import D

A=D/'analysis'
def run():
    g=pd.read_csv(A/'set_items.csv').query('cut==0.3 and policy=="set" and split!="earlier"')
    cols=['task','kind','symbol','split','unresolved','action','actual','state']
    g=g[cols].rename(columns={'split':'cohort'})
    assert g.task.is_unique and len(g)==1318
    assert (g.action.isna()==g.unresolved.eq(1)).all()
    v=pd.read_csv(A/'proposal_type_items.csv').query('threshold==0.3')
    t=pd.read_csv(A/'tokens.csv')
    r=v.merge(g,on=['task','kind','symbol','cohort'],validate='many_to_one')
    r=r.merge(t,on=['task','model'],validate='one_to_one')
    assert len(r)==3*len(g) and (r.truth==r.actual).all()
    r['rule']=r.action.fillna(0).astype(int)
    r['blank_or_alert']=(r.unresolved.eq(1)|r.rule.eq(1)).astype(int)
    assert r.groupby('task').blank_or_alert.nunique().eq(1).all()
    results=[]
    for (kind,m),s in r.groupby(['kind','model']):
        for name,z in [('pooled',s),*s.groupby('cohort')]:
            y=z.actual.astype(int)
            prev=None
            for route,request in [('none',np.zeros(len(z),bool)),('gaps',z.unresolved.eq(1)),
                                  ('gaps_alerts',z.blank_or_alert.eq(1)),('all',np.ones(len(z),bool))]:
                req=np.asarray(request,dtype=bool)
                assert len(req)==len(z)
                a=np.where(req,z.recount,z.rule)
                n=int(req.sum())
                b=z.loc[req]
                total=int(b.total_tokens.sum())
                fn=int((y*(1-a)).sum())
                fp=int(((1-y)*a).sum())
                error=5*fn+fp
                row=dict(kind=kind,model=m,sample=name,route=route,n=len(z),alerts=y.sum(),
                         rule_gaps=z.unresolved.sum(),rule_alerts=z.rule.sum(),requests=n,
                         unresolved_recount=int(len(b)-b.resolved.sum()),tokens=total,
                         prompt_tokens=b.prompt_tokens.sum(),completion_tokens=b.completion_tokens.sum(),
                         token_fraction=total/z.total_tokens.sum(),miss=fn,false_alarm=fp,
                         loss=error,loss100=100*error/len(z))
                if prev is not None:
                    delta=n-prev['requests']
                    gain=prev['loss']-error
                    row['additional_calls']=delta
                    row['error_units_saved']=gain
                    row['break_even_per_added_call']=gain/delta if delta else None
                    if delta==0:assert gain==0
                prev=row
                results.append(row)
    cols=['task','symbol','kind','cohort','model','truth','state','rule','unresolved','blank_or_alert','recount','resolved','total_tokens']
    r[cols].to_csv(A/'targeted_items.csv',index=False)
    f=pd.DataFrame(results)
    f.to_csv(A/'targeted_calls.csv',index=False,float_format='%.14g')
    print(f.query('sample=="pooled" and model=="qwen"')[['kind','route','n','requests','tokens','miss','false_alarm','break_even_per_added_call']].to_string(index=False))
if __name__=='__main__':run()
