"""Secondary cost accounting. Reuse all observations, inputs, actions and prices unchanged.

This is a comparison of reporting mandates and staff time, not a new fit. Completion
means no unresolved decisions under the policy. Apparent singletons may be wrong.
All durations, wages, relative costs and reviewer actions are assumptions.
"""
from pathlib import Path
import sys,math,json
import numpy as np
import pandas as pd
from itertools import product
from readout import NUM
from decisions import WAGE
from resample import draws,interval
from filings import D,DATA,lines
A=D/'analysis'
def workload():
    result=[]
    for root in [DATA,D/'external',D/'reserve',D/'mid']:
        ev=json.loads((root/'evidence.json').read_bytes())
        for x in lines(root/'items.jsonl'):
            passage=ev[x['task']]['full']
            result.append([x['task'],len(passage),len(passage.split()),len(NUM.findall(passage))])
    f=pd.DataFrame(result,columns=['task','characters','words','numerical'])
    p=DATA/'passage_sizes.csv'
    if p.exists():pd.testing.assert_frame_equal(pd.read_csv(p),f)
    else:f.to_csv(p,index=False)
def certainty_checks(x):
    # Three service obligations. The fourth audits every flagged tally, even a singleton.
    # The audit list is constructed before a human checks anything.
    blank=x.state.isin(['conflict','none'])
    many=x.state.eq('invariant')
    high=x.action.eq(1)
    return {'all_tallies':blank|many,'actions_only':blank,
            'tallies_for_flags':blank|(many&high),'audit_each_alert':blank|high}
def run():
    df=pd.read_csv(A/'set_items.csv',float_precision='round_trip')
    ext=pd.read_csv(DATA/'passage_sizes.csv')
    z=df.merge(ext,on='task',how='left',validate='many_to_one')
    assert z.words.notna().all() and len(ext)==2002 and len(z)==2002*12
    workload=[];economics=[];audit=[];savings=[];record_lost=[];stages=[];agreements=[];by_type=[]
    for (s,cut),data in z.groupby(['split','cut']):
        info=dict(split=s,cut=cut)
        indexed={p:g.sort_values('task').reset_index(drop=True) for p,g in data.groupby('policy')}
        x=indexed['set'];near=indexed['nearest'];one=indexed['unique']
        n=len(x)
        assert (x.task==near.task).all() and (x.task==one.task).all()
        assert (x.wrong_pair==one.wrong_pair).all() and not ((x.state=='invariant')&x.emitted.eq(1)).any()
        modes=certainty_checks(x)
        req=modes['actions_only'];many=modes['all_tallies']&~req
        assert req.sum()==x.unresolved.sum() and many.sum()==one.unresolved.sum()-req.sum()
        for name,mask in modes.items():
            ix=x[mask];docs=ix.drop_duplicates('meeting')
            no=x[~mask];nh=len(ix);nd=len(docs)
            unresolved_pairs=int(no.emitted.eq(0).sum())
            # Time readings count a single document opening when tasks share a meeting.
            workload.append(dict(**info,mandate=name,n=n,reviews=nh,reports=nd,words=docs.words.sum(),numbers=docs.numerical.sum(),
                                 flags_to_review=ix.actual.sum(),unpublished=unresolved_pairs,
                                 bad_published=no.wrong_pair.sum(),remaining_missed=no.fn.sum(),remaining_false=no.fp.sum(),
                                 minutes_5=5*nh,wages_5=WAGE*nh/12,minutes_batched=2*nd+3*nh,wages_batched=(2*nd+3*nh)*WAGE/60))
        if cut!=.3:continue
        for state,g in x.groupby('state'):
            i=near.loc[g.index]
            by_type.append(dict(**info,state=state,n=len(g),alerts=g.actual.sum(),firms=g.symbol.nunique(),reports=g.meeting.nunique(),
                                median_words=g.words.median(),median_numbers=g.numerical.median(),
                                displayed_wrong=g.wrong_pair.sum(),wrong_if_returned=g.wrong_action.sum(),
                                near_empty=i.unresolved.sum(),near_wrong_count=i.wrong_pair.sum(),
                                near_wrong_action=i.wrong_action.sum(),near_flag=i.action.eq(1).sum()))
        for r in x[x.candidate_n.gt(0)&x.includes_truth.eq(0)].itertuples():
            record_lost.append(dict(**info,task=r.task,for_votes=r.F,against_votes=r.A,reported_for=r.published_f,reported_against=r.published_a,
                                 wrong_action=r.wrong_action,source=r.vote_url))
        # Heterogeneous time scenarios. Checking a settled multi-row case costs five minutes.
        for low,high,empty,rate in product([2,5,10],[2,5,10,20],[2,5,10,20],[WAGE/2,WAGE,WAGE*2]):
            t=(x.state.eq('conflict').sum()*high+x.state.eq('none').sum()*empty)
            avoid=low*many.sum();t0=t+avoid
            economics.append(dict(**info,n=n,settled=low,conflict=high,empty=empty,wage=rate,review_all=t0,review_decisions=t,
                    saving_minutes=avoid,saving_fraction=avoid/t0,saving_wages=avoid*rate/60,
                    conflict_loss_breakeven=high*rate/60/(x.loc[x.state.eq('conflict'),'actual'].mean() or np.nan) if x.state.eq('conflict').any() else None))
        # A periodic quality-control audit can use leftover capacity. Analytic finite-population mean.
        for key,v in indexed.items():
            m=int(v.unresolved.sum());resolved=n-m;bad=int(v.wrong_pair.sum())
            visible_error=5*int(v.fn.sum()-v.missed_blank.sum())+int(v.fp.sum())
            for cap in [.02,.05,.1,.15,.2,.25,1.]:
                total=int(math.floor(n*cap+1e-10));spare=max(total-m,0)
                if total<m:continue
                assert 0<=spare<=resolved
                pct=spare/resolved
                prob=1-math.comb(resolved-bad,spare)/math.comb(resolved,spare) if spare<=resolved-bad else 1.
                audit.append(dict(**info,policy=key,n=n,cap=cap,reviews_for_gaps=m,spare=spare,cap_count=total,
                         resolved=resolved,audit_fraction=pct,wrong_pairs=bad,chance_find_any=prob,expected_wrong_pairs=bad*(1-pct),
                         expected_wrong_actions=v.wrong_action.sum()*(1-pct),residual_action_loss=visible_error*(1-pct),
                         loss100=100*(visible_error*(1-pct)+.1*total)/n))
        # A separate price for a wrong pair when a service releases one. Unreported rows carry
        # no publishing penalty. A service required to complete all numbers uses all_tallies.
        for k,v in indexed.items():
            m=v.unresolved.sum();missing=len(v)-m-v.emitted.sum()
            loss=5*(v.fn.sum()-v.missed_blank.sum())+v.fp.sum()+.1*m
            for beta in [0,.01,.025,.05,.1,.25,.5,1.,5.]:
                record=dict(**info,policy=k,n=n,reviews=m,unpublished=missing,wrong_published=v.wrong_pair.sum(),
                         action_cost=loss,price_wrong=beta,loss100=100*(loss+beta*v.wrong_pair.sum())/n)
                stages.append(record)
        # A competent tie-breaker can withhold counts and still recommend an action.
        # Summarize identical decisions separately from its additional decisions and abstentions.
        both=x.resolved.eq(1)&near.resolved.eq(1)
        assert (x.loc[both,'action']==near.loc[both,'action']).all()
        for name,mask in [('joint',both),('near_only',near.resolved.eq(1)&~both),
                          ('set_only',x.resolved.eq(1)&~both),('neither',~near.resolved.eq(1)&~x.resolved.eq(1))]:
            agreements.append(dict(**info,subset=name,n=int(mask.sum()),alerts=x.loc[mask,'actual'].sum(),
                             wrong_set=x.loc[mask,'wrong_action'].sum(),wrong_near=near.loc[mask,'wrong_action'].sum(),
                             wrong_print_near=near.loc[mask,'wrong_pair'].sum()))
        # Conditional comparison of review work and time with multi-item reports opened once.
        w=draws(x.symbol);nn=w.sum(1)
        def costs(mask):
            nr=mask.astype(int)
            single=mask&~x.meeting.where(mask).duplicated()
            assert single.sum()==x[mask].meeting.nunique()
            return {'checks':nr,'documents':single.astype(int),'batched_minutes':3*nr+2*single.astype(int),
                    'words':single*x.words,'numerical_fields':single*x.numerical}
        vals=costs(modes['all_tallies'])
        for label,mask in list(modes.items())[1:]:
            u=costs(mask)
            for name,j in vals.items():
                a=w@j.to_numpy();b=w@u[name].to_numpy()
                # Differences can be negative if audit_each_alert includes many singletons.
                vec=100*(a-b)/np.where(a>0,a,np.nan);p=100*(1-u[name].sum()/j.sum())
                lo,hi=interval(vec)
                savings.append(dict(**info,mandate=label,quantity=name,base=j.sum(),alternative=u[name].sum(),
                          reduction_pct=p,lo=lo,hi=hi,finite=int(np.isfinite(vec).sum())))
    for k,r in [('mandates',workload),('review_time',economics),('audit_spare',audit),('candidate_omissions',record_lost),
                ('work_saved',savings),('joint_loss',stages),('tie_comparison',agreements),('uncertainty_types',by_type)]:
        pd.DataFrame(r).to_csv(A/(k+'.csv'),index=False,float_format='%.13g')
    print(pd.DataFrame(workload).query('split=="mid" and cut==.3').round(3).to_string(index=False))
    print(pd.DataFrame(agreements).query('subset!="joint" and n>0').to_string(index=False))
if __name__=='__main__':
    if '--prepare' in sys.argv:workload()
    run()
