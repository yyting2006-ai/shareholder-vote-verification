"""Proposal-level evidence and policy results for resolving ambiguous matches."""
from filings import D,DATA,lines,save,jdump,sha,records,writecsv
from resolve import candidates,resolve
from readout import oppose,screen,read
from resample import draws,interval
from gaps import intervals,point
from decisions import BUDGETS
import numpy as np
import pandas as pd
import sys,json
A=D/'analysis'
CANDS=DATA/'candidate_pairs.jsonl'
def prepare():
    out=[]
    for base in [DATA,D/'external',D/'reserve']:
        rs=lines(base/'items.jsonl')
        ev=json.loads((base/'evidence.json').read_bytes())
        for t in rs:
            msg=ev[t['task']]['full'];query=t['target']
            pool=candidates(msg,query)
            control=read(msg,query)
            out.append(dict(task=t['task'],candidates=[list(p)+[dist] for p,dist in pool.items()],
                            local_header=control['bound'],numeric_rows=control['n_rows']))
    save(CANDS,out)
def logpaths():
    return [A/'filings.csv', A/'external_scored.csv', A/'reserve_scored.csv']
def score(ensemble):
    z={i['task']:i for base in [DATA,D/'external',D/'reserve'] for i in lines(base/'items.jsonl')}
    if ensemble:
        fields=['task','model','for_votes','against_votes','pair_valid','loose_F','loose_A','scope_hits']
        d=pd.concat([pd.read_csv(p,usecols=fields) for p in logpaths()],ignore_index=True)
        models=dict(list(d.groupby('task')))
        assert set(models)==set(z)
    results=[]
    for c in lines(CANDS):
        t=z[c['task']];raw=c['candidates']
        possible={(f,a):delta for f,a,delta in raw}
        proposals=[];orig=next(iter(possible)) if len(possible)==1 else None
        if ensemble:
            batch=models[c['task']]
            assert len(batch)==3 and set(batch.model)=={'qwen','llama','phi'}
            for member in batch.itertuples():
                val=None if pd.isna(member.loose_F) else (int(member.loose_F),int(member.loose_A))
                assert val==orig and int(member.scope_hits)==len(possible)
                if member.pair_valid==True:proposals.append((int(member.for_votes),int(member.against_votes)))
        near,quorum=resolve(possible,proposals)
        header=tuple(c['local_header']) if c['local_header'] is not None else None
        choices={'loose':orig,'anchor':header,'near':near}
        if ensemble:choices['quorum']=quorum
        f,a=t['F'],t['A'];key=(f,a);actual=t['alert']
        props={k:t[k] for k in ['task','symbol','year','date','meeting','kind','split','rec','dissent','F','A','vote_acc','proxy_acc','vote_url','proxy_url']}
        for p,pair in choices.items():
            alert=screen(oppose(pair,t['rec']))
            fn=int(actual==1 and alert!=1);fp=int(actual==0 and alert==1)
            results.append(dict(**props,policy=p,n_candidates=len(possible),truth_in_candidates=int(key in possible),actual=actual,
                       f=pair[0] if pair else None,a=pair[1] if pair else None,action=alert,positive=int(alert==1),
                       found=int(pair is not None),exact=int(pair==key),resolved=int(len(possible)>1 and pair is not None),
                       exact_resolution=int(len(possible)>1 and pair==key),fn=fn,fp=fp,
                       weighted_loss=fn*5+fp,wrong_value=int(pair is not None and pair!=key),unobserved_alert=int(pair is None and actual==1)))
    out=pd.DataFrame(results)
    assert not out.duplicated(['task','policy']).any()
    assert len(out)==len(z)*(4 if ensemble else 3)
    return out
def results(out,ensemble):
    label='' if ensemble else 'rule_'
    out.to_csv(A/(label+'resolution_items.csv'),index=False)
    stats=[];dist=[];price=[];records=[]
    for (split,p),g in out.groupby(['split','policy']):
        info=dict(split=split,policy=p);n=len(g)
        for name,x in [('overall',g)]+[(str(a),b) for a,b in g.groupby('year')]+list(g.groupby('kind')):
            stats.append(dict(**info,group=name,n=len(x),alerts=x.actual.sum(),firms=x.symbol.nunique(),meetings=x.meeting.nunique(),
                    multiple=(x.n_candidates>1).sum(),none=(x.n_candidates==0).sum(),outside=(x.truth_in_candidates==0).sum(),retained=x.found.sum(),exact=x.exact.sum(),wrong=x.wrong_value.sum(),
                    resolved=x.resolved.sum(),right_tie=x.exact_resolution.sum(),miss=x.fn.sum(),fp=x.fp.sum(),unseen=x.unobserved_alert.sum(),
                    cost=100*x.weighted_loss.mean(),blank=len(x)-x.found.sum()))
        for b in BUDGETS:price.extend([dict(**info,**r) for r in point(g,b)])
        dist.extend([dict(**info,**r) for r in intervals(g,.1)])
        for a in [0,1,2]:
            h=g[g.n_candidates.clip(upper=2)==a]
            records.append(dict(**info,scope=a,n=len(h),positive=h.actual.sum(),exact=h.exact.sum(),miss=h.fn.sum(),fp=h.fp.sum()))
    q=pd.DataFrame(stats)
    q.to_csv(A/(label+'resolution.csv'),index=False)
    pd.DataFrame(price).to_csv(A/(label+'resolution_pricing.csv'),index=False)
    pd.DataFrame(records).to_csv(A/(label+'resolution_scope.csv'),index=False)
    pd.DataFrame(dist).to_csv(A/(label+'resolution_intervals.csv'),index=False)
    print(q[q.group=='overall'].to_string(index=False))
    paired=[]
    for split,s in out.groupby('split'):
        data=s.pivot(index='task',columns='policy',values=['exact','weighted_loss','wrong_value','found','fn','fp'])
        g=s[s.policy=='loose'].set_index('task').reindex(data.index)
        w=draws(g.symbol)
        for p1,p2 in [('near','loose'),('quorum','loose'),('near','quorum'),('near','anchor')]:
            if ('exact',p1) not in data or ('exact',p2) not in data:continue
            for value in ['exact','weighted_loss','wrong_value','found','fn','fp']:
                v=(data[value,p1]-data[value,p2]).to_numpy(dtype=float)*100
                lo,hi=interval(w@v/w.sum(1))
                paired.append(dict(split=split,lhs=p1,rhs=p2,metric=value,estimate=v.mean(),lo=lo,hi=hi))
    pd.DataFrame(paired).to_csv(A/(label+'resolution_differences.csv'),index=False)
if __name__=='__main__':
    if '--prepare' in sys.argv:prepare()
    joint='--rules' not in sys.argv
    results(score(joint),joint)
