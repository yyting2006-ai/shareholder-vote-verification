"""Sensitivity to the difference between a fund's shares and an issuer's votes.
Build compact evidence with --prepare; the normal replay uses only those checks and allocations.
"""
import re,sys,json
from collections import defaultdict,Counter
from decimal import Decimal
import pandas as pd
import numpy as np
from filings import DATA,D,gettxt,sha,records,writecsv,lines
from funds_read import stream,val,DIR
from resample import draws,interval
A=D/'analysis'
# All patterns run against the public normalized proxy, before any joins to preferences.
ONE=r'(?:one\s*(?:\(1\)\s*)?|1\s*)vote\b'
SHARE=r'(?:common\s+|ordinary\s+)?shares?\b'
UNIT=re.compile(r'(?i)\b(?:'+ONE+r'\s+(?:per|on|for|in respect of|with respect to)\s+(?:every |each |one |each outstanding |each of (?:its|your) )?'+SHARE+
    r'|(?:each|every)\s+(?:(?:issued and )?outstanding\s+)?'+SHARE+r'[^.;!?]{0,110}\b(?:is|has|carries|represents|entitles|gives|may|receives)\b[^.;!?]{0,58}\b'+ONE+
    r'|(?:each|every)\s+(?:shareholder|stockholder|holder)\b[^.;!?]{0,90}\b'+ONE+r'[^.;!?]{0,26}\b(?:each|every)\s+share\b)')
BLOCK=re.compile(r'(?i)\b(?:class\s*[- ]?[b-z]\b[^.;]{0,35}\b(?:common|share|ordinary|stock|vote)|(?:shares?|common stock)\s+(?:of\s+)?class\s*[- ]?[b-z]\b|(?:multiple|dual)[- ]class (?:voting|share|stock|capital)|unequal voting rights|(?:two|three|four|five|six|seven|eight|nine|ten|fifteen|twenty|\d+\.\d+|[2-9]\d*|1\d+)\s+votes?\s+(?:per|for each)\s+share|(?:entitled|eligible|permitted)\s+to (?:exercise )?(?:cumulate|cumulative vot)|(?:may|can)\s+cumulate (?:the|their|your)\s*votes)')
def prepare():
    firm={x['task']:x for root in (DATA,D/'external') for x in lines(root/'items.jsonl')}
    meta=records(DIR/'matched.csv')
    task_ids=sorted({x['task'] for x in meta})
    targets={k:(x['task'],x['fund']) for x in meta if x['status']=='matched' for k in x['ids'].split('|')}
    statuses=[];proxy={}
    for u in task_ids:
        g=firm[u];acc=g['proxy_acc']
        if acc not in proxy:
            t=gettxt(acc.replace('-','')+'.htm')
            m=UNIT.search(t);b=BLOCK.search(t)
            proxy[acc]=dict(accession=acc,proxy=g['proxy_url'],unit=int(m is not None),exclude=int(b is not None),
                    begin=m.start() if m else None,end=m.end() if m else None,
                    witness_sha=sha(m[0].encode()) if m else None,veto_start=b.start() if b else None,veto_end=b.end() if b else None)
        statuses.append(dict(task=u,**proxy[acc]))
    writecsv(DIR/'proxy_units.csv',statuses)
    keys={};security=defaultdict(dict)
    for doc in records(DIR/'receipts.csv'):
        for uid,e in stream(doc):
            if uid not in targets:continue
            task,fund=targets[uid]
            # Anonymous, task-local identifier for the security. No proprietary identifier in release.
            cusip=val(e,'cusip').strip().upper()
            known=cusip not in ('','NONE','N/A','N.A.','000000000','NOT AVAILABLE') and len(cusip)==9
            sidx=security[task].setdefault(cusip,len(security[task])+1) if known else 0
            other=tuple(t.text for t in e.iterfind('.//{*}otherManager') if t.text)
            keys[uid]=dict(row=uid,task=task,fund=fund,local_security=sidx,managers=len(other),
                          total=val(e,'sharesVoted') or '0',on_loan=val(e,'sharesOnLoan') or '0')
        print(doc['fund'],doc['year'],len(keys),flush=True)
    assert set(keys)==set(targets)
    writecsv(DIR/'row_units.csv',list(keys.values()))
def run():
    gold={x['task']:x for root in (DATA,D/'external') for x in lines(root/'items.jsonl')}
    alloc=defaultdict(list)
    for t in records(DIR/'directions.csv'):
        alloc[t['row']].append((t['how'],t['alignment'],Decimal(t['shares'])))
    txt={r['task']:r for r in records(DIR/'proxy_units.csv')}
    batches=defaultdict(list);ids=defaultdict(set)
    for r in records(DIR/'row_units.csv'):
        s=r['task'];key=s,r['fund'];ids[s].add(int(r['local_security']))
        votes=tuple(sorted(alloc[r['row']]))
        signature=int(r['local_security']),Decimal(r['total']),Decimal(r['on_loan']),votes
        batches[key].append((signature,int(r['managers'])))
    ballots=[r for r in records(A/'fund_records.csv') if r['usable']=='True']
    assert len(ballots)==1550
    tallies=[];agreements=defaultdict(dict);ordinals=[]
    for r in ballots:
        u=r['task'];tag=r['fund'];key=u,tag
        members=batches[key]
        assert len(members)
        pairs=defaultdict(list)
        for signature,m in members:pairs[signature].append(m)
        for variant in ['all_rows','identical_once']:
            q=Counter()
            for (sec,tot,loan,allocations),j in pairs.items():
                mult=len(j) if variant=='all_rows' or sec==0 else 1
                for how,al,sz in allocations:
                    if how not in ('FOR','AGAINST') or al not in ('FOR','AGAINST') or sz<=0:continue
                    q[al]+=sz*mult
            yes,no=q['FOR'],q['AGAINST']
            opp=1 if no>yes else 0 if no<yes else None
            if variant=='all_rows':assert opp==int(float(r['opposes']))
            agreements[u,variant][tag]=yes,no,opp
            tallies.append(dict(task=u,fund=tag,variant=variant,original=int(float(r['opposes'])),opposed=opp,changed_direction=int(opp!=int(float(r['opposes']))),
                          records=len(members),unique_allocations=len(pairs),tag_repeat=int(any(len(set(x))>1 for x in pairs.values())),
                          with_board=yes,against_board=no))
    for (u,variant),vals in sorted(agreements.items()):
        if len(vals)!=3:continue
        g=gold[u];f,a=g['F'],g['A']
        if g['rec']=='AGAINST':f,a=a,f
        right=f-sum(v[0] for v in vals.values());left=a-sum(v[1] for v in vals.values())
        ok=min(right,left)>=0 and right+left>0
        score=int(10*left>3*(right+left)) if ok else None
        assert all(v[2] in (0,1) for v in vals.values())
        x=txt[u];match=int(0 not in ids[u] and len(ids[u])==1)
        keep=int(x['unit']=='1' and x['exclude']=='0' and match==1)
        ordinals.append(dict(task=u,symbol=g['symbol'],variant=variant,kind=g['kind'],any_opposition=max(v[2] for v in vals.values()),
            original=g['alert'],one_vote=x['unit'],veto=x['exclude'],security_match=match,unit_filter=keep,
            subtraction_valid=int(ok),residual_with=right,residual_against=left,residual_flag=score))
    writecsv(A/'fund_unit_directions.csv',tallies)
    writecsv(A/'fund_unit_items.csv',ordinals)
    z=pd.DataFrame(ordinals);assert len(z)==2*508
    summary=[]
    for v,r in z.groupby('variant'):
        for scope,b in [('all',r),('unit',r[r.unit_filter==1])]:
            for col in ['original','residual_flag']:
                t=b[b[col].notna()].copy()
                for part,df in [('all',t),*list(t.groupby('kind'))]:
                    y=df[col].to_numpy(int);o=df.any_opposition.to_numpy(int)
                    w=np.vstack([np.ones(len(df),dtype=np.int16),draws(df.symbol)])
                    n1=w@y;n0=w@(1-y);a=w@(o*y);b0=w@(o*(1-y))
                    t0=100*(a/np.where(n1,n1,np.nan)-b0/np.where(n0,n0,np.nan));lo,hi=interval(t0[1:])
                    summary.append(dict(variant=v,scope=scope,measure=col,group=part,n=len(df),firms=df.symbol.nunique(),
                         nflag=n1[0],aflag=a[0],other=n0[0],aother=b0[0],gap_pp=t0[0],lo=lo,hi=hi))
    cov=pd.DataFrame(summary)
    cov.to_csv(A/'fund_units.csv',index=False,float_format='%.13g')
    print(cov.query('group=="all"').round(2).to_string(index=False))
    xx=pd.DataFrame(tallies);print(xx[xx.variant=='all_rows'].groupby('fund').agg(rows=('records','sum'),records=('task','size'),repeats=('tag_repeat','sum')).to_string())
    print('Direction changes',xx.changed_direction.sum())
if __name__=='__main__':
    if '--prepare' in sys.argv:prepare()
    run()
