"""Audit use of the recommendation under fixed counts and score the exploratory decision-only probe."""
from decision_probe import *
from resample import draws,mean_ci,interval
import pandas as pd
import numpy as np
OUT=D/'analysis';MODELS=list(PROV)
def probe():
    rows=[];receipts=[]
    q={(v['task'],v['condition']):v['prompt'] for v in material()}
    meta={x['task']:x for x in lines(DATA/'items.jsonl')}
    for tag in MODELS:
        f=Z/(tag+'.jsonl')
        xs=lines(f)
        assert len(xs)==len(q)==len(set(x['call_id'] for x in xs))==1125
        receipts.append(dict(model=tag,n=len(xs),sha256=sha(f.read_bytes()),valid=sum(x['parse_ok'] for x in xs)))
        for x in xs:
            tid=x['task'];cond=x['condition']
            p=request(q[tid,cond]);c=meta[tid];gold=c['alert']
            assert digest([tag,PROV[tag]['sha256'],tid,cond,p])==x['call_id']
            assert digest(p)==x['query_sha256'] and x['model']==tag
            try:r=json.loads(x['response'])
            except ValueError:r={}
            assert x['parse_ok']==valid(r)
            assert (r['alert'] if valid(r) else None)==x['alert']
            h={'YES':1,'NO':0}.get(x['alert'])
            rows.append(dict(model=tag,task=tid,symbol=c['symbol'],kind=c['kind'],condition=cond,truth=gold,alert=h,n=1,
                correct=int(h==gold),wrong=int(h is not None and h!=gold),miss=int(h==0 and gold==1),false=int(h==1 and gold==0),
                unknown=int(h is None),invalid=int(not x['parse_ok'])))
    out=pd.DataFrame(rows);assert not out.duplicated(['task','condition','model']).any()
    out.to_csv(OUT/'probe_items.csv',index=False)
    fields=['n','correct','wrong','miss','false','unknown','invalid']
    out.groupby(['model','condition'])[fields].sum().to_csv(OUT/'probe_summary.csv')
    out.groupby(['model','condition','kind'])[fields].sum().to_csv(OUT/'probe_type.csv')
    paired=[]
    for m,t in out.groupby('model'):
        x=t.pivot(index='task',columns='condition',values='correct')
        w=draws(t[t.condition=='raw'].set_index('task').reindex(x.index).symbol)
        for a,b in [('raw',''),('opposition',''),('percent',''),('percent','raw'),('opposition','raw'),('percent','opposition')]:
            val=x[a]-(x[b] if b else 0)
            paired.append([m,a,b,*mean_ci(val,w)])
    pd.DataFrame(paired,columns=['model','lhs','rhs','mean','lo','hi']).to_csv(OUT/'probe_ci.csv',index=False)
    jdump(OUT/'probe_receipt.json',receipts)
def flip_tabs():
    x=pd.read_csv(OUT/'counterfactual_items.csv')
    x=x[(x.condition=='flip')].copy()
    x['same_wrong']=(~x.alert_pair)&x.alert_without_change
    x['changed_wrong']=(~x.alert_pair)&x.alert_changed
    x['omitted']=~x.both_actions
    x['asked_to_flip']=x.need_switch
    x['exact_decisions_failed']=x.correct_counts&~x.alert_pair
    x['yes_for_anti']=np.where(x.type=='SH',(x.alert_initial==1)&(x.alert_alternative==0),
                                              (x.alert_initial==0)&(x.alert_alternative==1))
    assert np.all(x[['same_wrong','changed_wrong','omitted','alert_pair']].sum(axis=1)==1)
    fields=['n','asked_to_flip','changed_known','both_winners','stable_correct','correct_counts','exact_decisions_failed','alert_pair',
            'same_wrong','changed_wrong','omitted','joint','joint_recount','both_count_pairs','alert_pair_recount','yes_for_anti']
    rows=[]
    for label,sub in [('all',x),('exact',x[x.correct_counts]),('later',x[x.split=='later']),('short',x[(x.split=='later')&x.correct_counts]),('nonpilot',x[x.pilot==0])]:
        for condition,s in [('any',sub),('switch',sub[sub.need_switch==1]),('constant',sub[sub.need_switch==0])]:
            r=s.groupby(['model','arm'])[fields].sum().reset_index()
            r.insert(0,'items',label);r.insert(1,'desired',condition)
            rows.append(r)
    pd.concat(rows).to_csv(OUT/'change_patterns.csv',index=False)
def triage_counts():
    h=pd.read_csv(OUT/'scored.csv');g=h[h.condition=='full']
    for base in ('external','reserve','mid'):
        y=pd.read_csv(OUT/(base+'_scored.csv'))
        y['correct_alert']=(y.direct==y.truth_alert).astype(int)
        g=pd.concat([g,y],ignore_index=True)
    g['abstains']=g.direct.isna().astype(int)
    g['wrong_if_exact']=((g.exact==1)&(g.correct_alert==0)).astype(int)
    g['explicit_wrong_if_exact']=((g.exact==1)&(g.correct_alert==0)&g.direct.notna()).astype(int)
    g['counter']=(g.truth!=g.rec).astype(int)
    g['n']=1
    out=[]
    for label,gg in [('all',g),('bytype',g)]:
        a=gg.assign(section=gg.kind if label=='bytype' else 'all')
        stats=['n','counter','right','exact','abstains','correct_alert','wrong_if_exact','explicit_wrong_if_exact']
        out.append(a.groupby(['model','split','section'])[stats].sum().reset_index())
    pd.concat(out).to_csv(OUT/'action_summary.csv',index=False)
    rows=[]
    # Unknown decisions versus errors among exact pairs. Conditional denominators are explicit.
    for (m,split),s in g.groupby(['model','split']):
        w=draws(s.symbol)
        y=s.truth_alert.values.astype(int)
        a=(s.direct==1).to_numpy().astype(int)
        b=(s.reported_rate>.30).to_numpy().astype(int)
        t=s.exact.to_numpy().astype(int)
        den=w@t;den=np.where(den>0,den,np.nan)
        for metric,vec in [('wrong_given_exact',s.wrong_if_exact.values),('known_wrong_given_exact',s.explicit_wrong_if_exact.values),('abstain_given_exact',s.abstains.values*t),('direct_silent_to_recount_silent',(b==y).astype(int)-(a==y).astype(int))]:
            if metric.endswith('_exact'):
                low,high=interval((w@vec)/den);mean=vec.sum()/t.sum() if t.sum() else np.nan
                k=t.sum()
            else:
                mean,low,high=mean_ci(vec,w);k=len(s)
            rows.append(dict(model=m,cohort=split,metric=metric,n=k,value=mean,lo=low,hi=high))
    pd.DataFrame(rows).to_csv(OUT/'action_ci.csv',index=False)
if __name__=='__main__':
    probe();flip_tabs();triage_counts()
