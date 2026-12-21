"""Recover fund directions only after freezing the fund-by-item linkage."""
from funds_read import *
from resample import draws,interval
import pandas as pd
import numpy as np
from decimal import Decimal
from collections import defaultdict
OUT=D/'analysis'
def check():
    lock=json.loads((D/'protocol/funds_lock.json').read_bytes())
    for k,h in lock['files'].items():
        if k.startswith('funds/') and not (D/k).exists():continue
        assert sha((D/k).read_bytes())==h,k
def parse():
    check()
    match=records(DIR/'matched.csv')
    use={k:(x['task'],x['fund']) for x in match if x['status']=='matched' for k in x['ids'].split('|')}
    allrows=[];visited=set();audit=[]
    for rec in records(DIR/'receipts.csv'):
        for key,e in stream(rec):
            if key not in use:continue
            task,fund=use[key]
            assert fund==rec['fund'] and key not in visited
            visited.add(key)
            lines0=list(e.iterfind('.//{*}voteRecord'))
            total=Decimal(val(e,'sharesVoted') or '0')
            now=Decimal(0)
            for i,b in enumerate(lines0):
                n=val(b,'sharesVoted')
                if not n and len(lines0)==1:n=str(total)
                y=Decimal(n or '0');now+=y
                allrows.append(dict(task=task,fund=fund,row=key,index=i,how=val(b,'howVoted'),alignment=val(b,'managementRecommendation'),shares=str(y)))
            audit.append(dict(row=key,task=task,fund=fund,reported=total,allocated=now,absolute_gap=abs(total-now)))
        print(rec['fund'],rec['year'],len(visited),flush=True)
    assert set(use)==visited
    writecsv(DIR/'directions.csv',allrows);writecsv(DIR/'shares_check.csv',audit)
    print('record counts',Counter((x['how'],x['alignment']) for x in allrows),'gap over 1 share',sum(q['absolute_gap']>1 for q in audit))
def table():
    check()
    pairs=records(DIR/'matched.csv')
    d=defaultdict(list);keys=defaultdict(list)
    for row in records(DIR/'directions.csv'):d[row['task'],row['fund']].append(row)
    tally=[];binary={'FOR','AGAINST'}
    for x in pairs:
        votes=Counter();rec=set();unknown=0.
        for v in d[x['task'],x['fund']]:
            qty=float(v['shares']);how=v['how'];al=v['alignment']
            if qty<=0: continue
            if how not in binary or al not in binary:
                unknown+=qty;continue
            implied=how if al=='FOR' else ('FOR' if how=='AGAINST' else 'AGAINST')
            rec.add(implied)
            votes[al]+=qty
        a,b=votes['FOR'],votes['AGAINST']
        cat='ambiguous' if len(rec)>1 else next(iter(rec)) if rec else 'unavailable'
        usable=(a+b)>0 and a!=b and len(rec)==1
        tally.append(dict(task=x['task'],fund=x['fund'],linked=x['status']=='matched',nraw=int(x['nraw']),relative_for=a,relative_against=b,abstain_or_other=unknown,
             implied=cat,consistent=len(rec)==1,split_vote=min(a,b)>0,usable=usable,opposes=int(b>a) if usable else None,
             # What follows is the explicit sensitivity to splitting or a tie.
             minority=int(b>0) if a+b>0 and len(rec)==1 else None))
    df=pd.DataFrame(tally)
    cases=pd.concat([pd.read_csv(base/'items.csv') for base in [DATA,D/'external']])
    cases=cases[cases.date.between('2025-01-01','2026-06-30')]
    df=df.merge(cases[['task','rec','year','symbol','meeting','kind','split','dissent','alert']],on='task',validate='many_to_one')
    assert len(df)==3*531 and not df.duplicated(['task','fund']).any()
    df['agrees']=(df.implied==df.rec)&df.consistent
    df['mismatch']=(df.implied!=df.rec)&df.consistent
    df.to_csv(OUT/'fund_records.csv',index=False,float_format='%.14g')
    metrics=['linked','split_vote','consistent','agrees','mismatch','usable','opposes','minority']
    report=df.groupby(['fund','split','kind'])[metrics].sum()
    print(report.to_string());print(df[metrics].sum().to_dict())
    report.to_csv(OUT/'fund_summary.csv')
    results=[]
    y=cases[['task','year','meeting','symbol','kind','split','dissent','alert']].copy()
    for value in ['opposes','minority']:
        x=df.pivot(index='task',columns='fund',values=value).reindex(y.task)
        cnt=x.notna().sum(axis=1);opp=x.sum(axis=1)
        y.loc[:,value+'_k']=cnt.to_numpy()
        y.loc[:,value+'_n']=opp.to_numpy()
        for fund in SERIES:
            y.loc[:,value+'_'+fund]=x[fund].to_numpy()
    y=y.merge(pd.read_csv(OUT/'rule_items.csv').query("policy=='loose'")[['task','found','fn']],on='task',validate='one_to_one')
    y.to_csv(OUT/'fund_proposals.csv',index=False)
    for group,test in [('both',y),('late',y[y.split=='later']),('outside',y[y.split=='external'])]:
        for kind,sub in [('all',test),('PAY',test[test.kind=='PAY']),('SH',test[test.kind=='SH'])]:
            for metric in ['opposes','minority']:
                for coverage in ['three','at_least_one',*SERIES]:
                    if coverage in SERIES:
                        choice=sub[metric+'_'+coverage];z=sub[choice.notna()];a=choice[choice.notna()].to_numpy()
                    else:
                        z=sub[sub[metric+'_k']>=(3 if coverage=='three' else 1)]
                        a=(z[metric+'_n']>0).to_numpy().astype(int)
                    if not len(z):continue
                    w=draws(z.symbol)
                    p=z.alert.to_numpy();n1=p.sum();n0=len(z)-n1
                    def calc(flag):
                        n=w@flag
                        return (w@(flag*a))/np.where(n>0,n,np.nan)
                    if n1*n0:
                        lo,hi=interval(calc(p)-calc(1-p))
                        gap=(a@p)/n1-(a@(1-p))/n0
                    else:lo=hi=gap=np.nan
                    results.append(dict(cohort=group,kind=kind,metric=metric,coverage=coverage,n_eligible=len(sub),n=len(z),firms=z.symbol.nunique(),
                                  n1=n1,o1=int(a@p),n0=n0,o0=int(a@(1-p)),gap=gap,lo=lo,hi=hi,missing_alerts=z.fn.sum(),affected_missing=int(a@z.fn)))
    res=pd.DataFrame(results)
    res.to_csv(OUT/'fund_contrasts.csv',index=False,float_format='%.12g')
    print(res.query("coverage=='three' and metric=='opposes'").round(3).to_string(index=False))
if __name__=='__main__':
    if '--extract' in sys.argv:parse()
    table()
