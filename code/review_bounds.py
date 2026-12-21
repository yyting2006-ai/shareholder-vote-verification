"""Exact workload comparison for the four evaluation cohorts at the original 10% item cap.
Secondary analysis. No estimates of human speed, wages, response quality or behavior enter it.
Run after code/replay.py --part rules, or on the shipped numeric inputs. Standard library only.
"""
from collections import Counter, defaultdict
import csv,json,math
from fractions import Fraction as F
from pathlib import Path
D=Path(__file__).resolve().parents[1]
A=D/'analysis'
SPLITS=('later','external','reserve','mid')
CUTS=(20,30,40,50)
def read_table(name):
    with (D/name).open(encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream))
def records(paths):
    for f in paths:
        with (D/f).open(encoding='utf8') as stream:
            for row in stream:yield json.loads(row)
def first_order_inclusion(total,selected,multiplicity):
    """Probability that a particular report is read under sampling without replacement."""
    assert 0<=selected<=total and 0<=multiplicity<=total
    return 1-F(math.comb(total-multiplicity,selected),math.comb(total,selected))
def critical(g,d,k):
    """Break-even mean time ratio, D vs omitted G minus D. None means no finite boundary."""
    if not 0<d<=k<=g or d==g:raise ValueError('Require 0 < D <= K <= G and D < G')
    return None if g==k else F(k*(g-d),d*(g-k))
def reach_all(g,m,k):
    # This is sampling without replacement, conditional on the observed votes.
    # With no relevant alert, report the quantity as inapplicable.
    assert 0<=m<=g and 0<=k<=g
    return F(math.comb(k,m),math.comb(g,m)) if m else None
def task_state(pairs,rec,cut):
    """Use only the candidate count pairs, proxy direction and strict cutoff."""
    sides={100*(a if rec=='FOR' else f)>cut*(f+a) for f,a in pairs}
    if not pairs:return 'none'
    if len(sides)==2:return 'conflict'
    return 'single' if len(pairs)==1 else 'invariant'
def expected_inputs(gaps,k,docinfo):
    meetings=Counter(gaps.values())
    docs=tokens=numbers=F(0)
    for key,m in meetings.items():
        p=first_order_inclusion(len(gaps),k,m)
        words,numeric=docinfo[key]
        docs+=p;tokens+=words*p;numbers+=numeric*p
    return dict(checks=F(k),reports=docs,tokens=tokens,numbers=numbers)
def output(path,rows):
    def cell(v):
        if v is None:return ''
        if isinstance(v,F):return v.numerator if v.denominator==1 else format(float(v),'.15g')
        return v
    with path.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        for row in rows:w.writerow({k:cell(v)for k,v in row.items()})
def run():
    sizes={r['task']:(int(r['words']),int(r['numerical']))for r in read_table('data/passage_sizes.csv')}
    items={r['task']:r for r in records([f+'/items.jsonl' for f in ['data','external','reserve','mid']])}
    cand={r['task']:{(a,b)for a,b,h in r['candidates']} for r in records(['data/candidate_pairs.jsonl','mid/candidate_pairs.jsonl'])}
    assert len(items)==2002 and set(items)==set(cand)==set(sizes)
    docinfo={}
    for i,row in items.items():
        assert row['rec'] in ['FOR','AGAINST'] and all(f>=0 and a>=0 and f+a>0 for f,a in cand[i])
        assert docinfo.setdefault(row['meeting'],sizes[i])==sizes[i]
    assert len(docinfo)==1369
    mandates={(u['split'],round(100*float(u['cut'])),u['mandate']):u for u in read_table('analysis/mandates.csv')}
    curves={(u['split'],round(100*float(u['cut'])),u['policy']):u for u in read_table('analysis/set_curves.csv')if float(u['cap'])==.1}
    summary=[];ratios=[];identities=[]
    for name in SPLITS:
        subset={i:r for i,r in items.items() if r['split']==name}
        for pct in CUTS:
            states={i:task_state(cand[i],r['rec'],pct)for i,r in subset.items()}
            freq=Counter(states.values())
            gaps={i:subset[i]['meeting'] for i in states if states[i]!='single'}
            required={i:v for i,v in gaps.items() if states[i]!='invariant'}
            assert required.items()<=gaps.items()
            n=len(subset);slots=n//10;g=len(gaps);d=len(required);k=min(slots,g)
            assert 0<d<=k and d<g
            for i,m in sorted(gaps.items()):
                identities.append(dict(split=name,threshold_pct=pct,task=i,meeting=m,state=states[i],
                   p_uniform=F(k,g),p_targeted=int(i in required),tokens=sizes[i][0],numbers=sizes[i][1]))
            all_inputs=expected_inputs(gaps,g,docinfo)
            random_inputs=expected_inputs(gaps,k,docinfo)
            targeted=expected_inputs(required,d,docinfo)
            for code,vec in [('all_tallies',all_inputs),('actions_only',targeted)]:
                ref=mandates[(name,pct,code)]
                assert all(vec[v]==int(ref[r]) for v,r in [('checks','reviews'),('reports','reports'),('tokens','words'),('numbers','numbers')])
            assert int(curves[(name,pct,'unique')]['examined'])==k and int(curves[(name,pct,'set')]['examined'])==d
            bound=critical(g,d,k)
            if bound is not None:assert d*bound==F(k,g)*(d*bound+g-d)
            res=dict(split=name,threshold_pct=pct,n=n,slots=slots,gaps=g,required=d,omitted=g-d,
                 conflicts=freq['conflict'],no_candidate=freq['none'],uniform_checks=k,break_even_ratio=bound,
                 boundary='all_gaps_fit' if bound is None else 'finite',ratio_exact=str(bound)if bound is not None else '')
            # Outcomes are used for evaluation only, after locking the two queues.
            relevant={i for i in gaps if 100*(subset[i]['A'] if subset[i]['rec']=='FOR'else subset[i]['F'])>pct*(subset[i]['F']+subset[i]['A'])}
            missing=relevant.intersection(required)
            stable_alerts=relevant.difference(required)
            immediate={i for i in stable_alerts if all(100*(a if subset[i]['rec']=='FOR'else f)>pct*(a+f)for f,a in cand[i])}
            assert len(relevant)==int(mandates[name,pct,'all_tallies']['flags_to_review'])
            assert len(missing)==int(mandates[name,pct,'actions_only']['flags_to_review'])
            res.update(gap_alerts=len(relevant),unresolved_alerts=len(missing),
                       automatic_correct_gap_alerts=len(immediate),
                       uniform_reach_all_cap=reach_all(g,len(missing),k),
                       uniform_reach_all_matched=reach_all(g,len(missing),d),
                       targeted_reach_all=reach_all(d,len(missing),d))
            gains=[]
            for key in all_inputs:
                a=random_inputs[key];b=targeted[key]
                gain=100*(1-b/a)
                gains.append(gain)
                res.update({'full_'+key:all_inputs[key],'random_'+key:a,'decision_'+key:b,'reduction_pct_'+key:gain})
            res.update(min_reduction_pct=min(gains),max_reduction_pct=max(gains))
            summary.append(res)
            for r in [F(1,2),F(1),F(2),F(3),F(4),F(5),F(6),F(8)]+([] if bound is None else [bound]):
                full=d*r+(g-d)
                expected=F(k,g)*full
                time=d*r
                assert (time<expected)==(bound is None or r<bound)
                ratios.append(dict(split=name,threshold_pct=pct,ratio=r,assumed_units_per_omitted_check=1,
                     uniform_time=expected,decision_time=time,change_pct=100*(1-time/expected),
                     result='equal' if expected==time else ('lower' if time<expected else 'higher')))
    assert len(summary)==16
    A.mkdir(exist_ok=True)
    for f,rows in [('review_bounds',summary),('review_ratios',ratios),('review_queues',identities)]:
        output(A/(f+'.csv'),rows)
    for r in summary:
        if r['threshold_pct']==30:print(r['split'],r['gaps'],r['required'],r['uniform_checks'],r['ratio_exact']or 'all fit',
                                           round(float(r['min_reduction_pct']),2),round(float(r['max_reduction_pct']),2))
    return summary
if __name__=='__main__':run()
