"""Replay a decision without an identified count. Preserve pre-intervention scores."""
from action_set import decision,priority
from resolve import candidates,resolve
from readout import read,screen,oppose
from decisions import WAGE,weights
from resample import draws,interval
from filings import *
import numpy as np
import pandas as pd
from fractions import Fraction
A=D/'analysis';M=D/'mid'
def final_pairs():
    lock=json.loads((D/'protocol/mid_cases_lock.json').read_bytes())
    for p,h in lock['files'].items(): assert sha((D/p).read_bytes())==h,p
    ev=json.loads((M/'evidence.json').read_bytes())
    out=[]
    for x in lines(M/'items.jsonl'):
        t=ev[x['task']]['full'];target=x['target']
        pool=candidates(t,target);r=read(t,target)
        out.append(dict(task=x['task'],candidates=[list(k)+[h] for k,h in pool.items()],local_header=r['bound'],numeric_rows=r['n_rows']))
    save(M/'candidate_pairs.jsonl',out)
def population(final):
    paths=[DATA,D/'external',D/'reserve']+([M] if final else [])
    gold={x['task']:x for base in paths for x in lines(base/'items.jsonl')}
    log=lines(DATA/'candidate_pairs.jsonl')+(lines(M/'candidate_pairs.jsonl') if final else [])
    assert set(gold)=={x['task'] for x in log} and len(gold)==len(log)
    out=[]
    for z in log:
        t=gold[z['task']];k=t['task'];side=t['rec'];star=t['F'],t['A']
        pool={(f,a):delta for f,a,delta in z['candidates']}
        near,_=resolve(pool,[])
        def share(v):
            return Fraction(v[1] if side=='FOR' else v[0],sum(v))
        ds=[float(share(c)) for c in pool]
        for thresh in [.2,.3,.4,.5]:
            cutoff=Fraction(str(thresh));y=int(share(star)>cutoff)
            act,pair,status=decision(pool,side,thresh)
            if act is not None and star in pool:assert act==y
            item={h:t[h] for h in ['task','symbol','year','date','meeting','kind','split','rec','F','A','dissent','vote_url','proxy_url']}
            info=dict(**item,cut=thresh,actual=y,state=status,candidate_n=len(pool),includes_truth=int(star in pool),
                  bound_low=min(ds) if ds else None,bound_high=max(ds) if ds else None)
            for name,val,answer in [('unique',pair,screen(oppose(pair,side),thresh)),('nearest',near,screen(oppose(near,side),thresh)),('set',pair,act)]:
                unresolved=int(answer is None)
                reviewpriority=0 if not unresolved else 1+int(name=='set' and status=='conflict')
                out.append(dict(**info,policy=name,emitted=int(val!=None),exact=int(star==val),wrong_pair=int(val!=None and val!=star),
                     published_f=val[0] if val else None,published_a=val[1] if val else None,
                     action=answer,resolved=1-unresolved,wrong_action=int(not unresolved and answer!=y),
                     fn=int(y==1 and answer!=1),fp=int(y==0 and answer==1),missed_blank=int(y==1 and unresolved),
                     unresolved=unresolved,priority=reviewpriority))
    return pd.DataFrame(out)
def evaluate_one(x,cap,lam=5.,q=1.,h=0.,price=.1):
    n=len(x)
    b=min(int(x.unresolved.sum()),int(np.floor(n*cap+1e-10)))
    w=weights(x.priority.to_numpy(),b)
    assert np.isclose(w.sum(),b) and np.isclose(w@x.resolved.to_numpy(),0)
    fn=x.fn.sum()-q*w@x.fn.to_numpy()
    fp=x.fp.sum()+h*w@(1-x.actual.to_numpy())
    cost=lam*fn+fp+price*b
    return dict(cap=cap,n=n,examined=b,remaining=int(x.unresolved.sum())-b,miss=fn,fp=fp,correction=q,harm=h,
            ratio=lam,cost=price,hours5=b/12,wage5=b*WAGE/12,loss100=100*cost/n,
            incorrect_numeric=int(x.wrong_pair.sum()),numeric_missing=int(n-x.emitted.sum()-b))
def summarize(z):
    stats=[];points=[];mix=[];symbols=[];risk=[];rates=[]
    for (s,cut),part in z.groupby(['split','cut']):
        common=part[part.policy=='set'].sort_values('task').reset_index(drop=True)
        assert np.array_equal(common.priority,priority(common.state))
        mix.append(common.groupby('state').agg(n=('task','size'),alerts=('actual','sum'),correct_available=('includes_truth','sum'),firms=('symbol','nunique')).reset_index().assign(split=s,cut=cut))
        n=len(common)
        for p,x in part.groupby('policy'):
            meta=dict(split=s,cut=cut,policy=p)
            for unit,u in [('all',x)]+list(x.groupby('kind'))+[(str(k),b) for k,b in x.groupby('year')]:
                stats.append(dict(**meta,group=unit,n=len(u),npos=u.actual.sum(),nfirms=u.symbol.nunique(),nmeet=u.meeting.nunique(),
                           nonempty=(u.candidate_n>0).sum(),in_pool=u.includes_truth.sum(),outside_nonempty=((u.candidate_n>0)&(u.includes_truth==0)).sum(),
                           shown=u.emitted.sum(),exact=u.exact.sum(),bad_counts=u.wrong_pair.sum(),resolved=u.resolved.sum(),
                           unknown=u.unresolved.sum(),unknown_docs=u[u.unresolved==1].meeting.nunique(),wrong=u.wrong_action.sum(),fn=u.fn.sum(),fp=u.fp.sum(),
                           official_discards=u.missed_blank.sum(),loss100=100*(5*u.fn.sum()+u.fp.sum())/len(u)))
            for cap in [0,.02,.05,.1,.15,.2,.25,.5,1]:
                points.append(dict(**meta,**evaluate_one(x,cap)))
                if cut==.3 and cap in [.1,1]:
                    for cs in [.05,.1,.2,.5]:
                        for ratio in [1,2,5,10,20]:
                            for q,h in [(1.,0),(.9,.01),(.9,.05),(.8,0)]:
                                rates.append(dict(**meta,**evaluate_one(x,cap,ratio,q,h,cs)))
        if cut!=.3:continue
        w=draws(common.symbol);N=w.sum(1)
        metrics={}
        for p,x in part.groupby('policy'):
            x=x.sort_values('task',ignore_index=True);assert (x.task==common.task).all()
            for key in ['wrong_action','wrong_pair','unresolved','exact','includes_truth','missed_blank']:
                v=x[key].to_numpy()
                metrics[(p,key)]=(v.mean()*100,(w@v)*100/N)
            # Counts in each priority group are functions of the sampled portfolio.
            first=(x.priority==2).to_numpy().astype(int);last=(x.priority==1).to_numpy().astype(int)
            denom2=w@first;denom1=w@last
            amt2=w@(first*x.fn.to_numpy());amt1=w@(last*x.fn.to_numpy())
            baseloss=w@(5*x.fn.to_numpy()+x.fp.to_numpy())
            for cap in [0,.10,1]:
                k=np.floor(N*cap+1e-10);a=np.minimum(k,denom2);b=np.minimum(k-a,denom1)
                total=baseloss-5*(amt2*a/np.maximum(denom2,1)+amt1*b/np.maximum(denom1,1))+.1*(a+b)
                ans=evaluate_one(x,cap)
                metrics[p,'loss_'+str(cap)]=(ans['loss100'],100*total/N)
            keep=w@x.resolved.to_numpy()
            wrong=w@x.wrong_action.to_numpy()
            point=x.wrong_action.sum()/x.resolved.sum()
            metrics[p,'error_among_resolved']=(point*100,100*wrong/np.where(keep>0,keep,np.nan))
        for (p,k),(v,r) in metrics.items():
            risk.append(dict(split=s,metric=k,lhs=p,rhs='',value=v,lo=interval(r)[0],hi=interval(r)[1]))
        for lhs,rhs in [('unique','set'),('nearest','set'),('unique','nearest')]:
            for policy,k in metrics:
                if policy!=lhs:continue
                v0,s0=metrics[lhs,k];v1,s1=metrics[rhs,k];a,b=interval(s0-s1)
                risk.append(dict(split=s,metric=k,lhs=lhs,rhs=rhs,value=v0-v1,lo=a,hi=b))
        multiple=(common.candidate_n>1).to_numpy(int);decision_only=(common.state=='invariant').to_numpy(int)
        denominator=(w@common.unresolved.to_numpy())+(w@decision_only)
        for y,label in [(w@multiple,'share_invariant_among_multiple'),(denominator,'fraction_checks_saved')]:
            gain=w@decision_only
            ratio=100*gain/np.where(y>0,y,np.nan);a,b=interval(ratio)
            value=100*decision_only.sum()/(multiple.sum() if label.startswith('share') else common.unresolved.sum()+decision_only.sum())
            risk.append(dict(split=s,metric=label,lhs='set',rhs='',value=value,lo=a,hi=b))
    for name,v in [('summaries',stats),('curves',points),('ci',risk),('sensitivity',rates),('mix',pd.concat(mix))]:
        pd.DataFrame(v).to_csv(A/('set_'+name+'.csv'),index=False,float_format='%.14g')
    print(pd.DataFrame(stats).query("group=='all' and cut==.3")[['split','policy','n','npos','nonempty','in_pool','bad_counts','unknown','wrong','fn','fp','loss100']].round(3).to_string(index=False))
if __name__=='__main__':
    if '--prepare' in sys.argv:final_pairs()
    z=population('--preview' not in sys.argv)
    z.to_csv(A/'set_items.csv',index=False,float_format='%.14g')
    summarize(z)
