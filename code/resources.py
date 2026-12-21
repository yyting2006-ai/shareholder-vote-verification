"""Model-call budget for the unreviewed policies, replayed on logged requests."""
from filings import *
import pandas as pd
import numpy as np
from decisions import WAGE
A=D/'analysis'
def raw():
    rows=[]
    for label,root in [('first',D/'predictions'),('external',D/'external'),('reserve',D/'reserve'),('mid',D/'mid')]:
        for m in ['qwen','phi','llama']:
            for r in lines(root/(m+'.jsonl')):
                if r['condition']!='full':continue
                p=r['usage']
                rows.append(dict(task=r['task'],model=m,prompt_tokens=p['prompt_tokens'],completion_tokens=p['completion_tokens'],total_tokens=p['total_tokens']))
    z=pd.DataFrame(rows)
    assert np.all(z.total_tokens==z.prompt_tokens+z.completion_tokens) and not z.duplicated(['task','model']).any()
    z.to_csv(A/'tokens.csv',index=False)
    return z
def run():
    tokens=raw()
    allinputs=pd.concat([pd.read_csv(A/(f+'.csv')) for f in ['filings','external_scored','reserve_scored','mid_scored']],ignore_index=True)
    means=[];tallies=[]
    for (group,m),sub in allinputs.groupby(['split','model']):
        d=sub.set_index('task')
        c=tokens[tokens.model==m].set_index('task').reindex(d.index)
        assert c.total_tokens.notna().all()
        for policy in ['direct','local_first','unique_first','multi_only']:
            if policy=='direct':sel=d.index.notna()
            elif policy=='local_first':sel=d.anchor_rate.isna()
            elif policy=='unique_first':sel=d.loose_rate.isna()
            else:sel=d.scope_hits>1
            t=c[sel].sum()
            means.append(dict(cohort=group,model=m,policy=policy,n=len(c),n_queries=sel.sum(),fraction=sel.mean(),prompt=t.prompt_tokens,completion=t.completion_tokens,
                     total=t.total_tokens,token_reduction=1-t.total_tokens/c.total_tokens.sum()))
        x=d[d.loose_rate.isna()]
        a=x.literal_rate
        ok=a.notna()
        exact=(x.for_votes==x.true_F)&(x.against_votes==x.true_A)
        y=x.truth_alert
        action=(a>.3).astype(int)
        fneg=int(((y==1)&(action==0)).sum());fp=int(((y==0)&(action==1)).sum())
        mislead=int((ok&~exact).sum())
        fees=len(x)*5*WAGE/60
        # In units of the cost of a false escalation with a silent default and no review.
        gain=5*y.sum()-5*fneg-fp
        tallies.append(dict(cohort=group,model=m,n=len(c),gaps=len(x),eligible_alerts=int(y.sum()),filled=int(ok.sum()),unresolved=len(x)-int(ok.sum()),
               exact=int((ok&exact).sum()),wrong_pair=mislead,miss=fneg,fp=fp,recovered=int(y.sum())-fneg,
               changed_error_cost=gain,net_unit_value_per_request=gain/len(x) if len(x) else None,checking_every_gap=fees,
               residual_checks_after_assistance=int((~ok).sum())))
    pd.DataFrame(means).to_csv(A/'token_use.csv',index=False,float_format='%.12g')
    pd.DataFrame(tallies).to_csv(A/'model_fallback.csv',index=False,float_format='%.12g')
if __name__=='__main__':run()
