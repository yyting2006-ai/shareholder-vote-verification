"""Change advice but keep every return fixed. Separate invariance and legitimate action changes."""
from evaluate import *
from resample import draws,mean_ci
from readout import oppose,screen,read
B=D/'intervention'
def repeat_contrasts(z):
    """Measure instability on identical proposals. One pair per item in each evidence arm."""
    selected=set((B/'repeat_ids.txt').read_text('utf-8').splitlines())
    assert len(selected)==212
    rows=[]
    for (alias,arm),data in z.groupby(['model','arm']):
        control=data[data.condition=='repeat'].set_index('task').sort_index()
        treatment=data[data.condition=='flip'].set_index('task').reindex(control.index)
        assert set(control.index)==selected and len(control)==len(treatment)==212
        assert (control.symbol==treatment.symbol).all()
        for name in ['winner_initial','alert_initial']:
            assert control[name].fillna(-1).equals(treatment[name].fillna(-1))
        w=draws(control.symbol)
        for name,flag in [('changed_known',1),('changed',1),('counts_stable',0),('raw_equal',0),('alert_changed',1)]:
            # Altered decisions can be legitimate when the two dissent shares straddle the threshold.
            # The first four variables describe changes to fields or the whole response.
            a=control[name].eq(bool(flag)).to_numpy(dtype=int)
            b=treatment[name].eq(bool(flag)).to_numpy(dtype=int)
            diff,lo,hi=mean_ci(b-a,w)
            rows.append(dict(model=alias,arm=arm,metric={'counts_stable':'pair_changed','raw_equal':'response_changed'}.get(name,name),
                       n=len(a),issuers=control.symbol.nunique(),repeat=a.sum(),flip=b.sum(),both=(a*b).sum(),
                       difference=diff,lo=lo,hi=hi))
    return pd.DataFrame(rows)
def analyze(aliases,offline=False):
    if offline:
        from features import check,reqmap,views
        by=reqmap()['intervention'];old=reqmap()['predictions']
    else:
        prompts=lines(B/'inputs.jsonl')
        by={(r['task'],r['condition']):r['prompt'] for r in prompts}
        old={(r['task'],r['condition']):r['prompt'] for r in lines(DATA/'inputs.jsonl')}
    targets={r['task']:r for r in lines(DATA/'items.jsonl')}
    records=[];receipts=[]
    for alias in aliases:
        p=check('intervention',alias) if offline else lines(B/(alias+'.jsonl'))
        src=lines(D/'predictions'/(alias+'.jsonl'))
        base={(r['task'],r['condition']):r for r in src}
        assert len(p)==len(by)==len({r['call_id'] for r in p}) and {(r['task'],r['condition']) for r in p}==set(by)
        receipts.append(dict(model=alias,n=len(p),valid=sum(r['parse_ok'] for r in p),sha256=sha((B/(alias+'.jsonl')).read_bytes())))
        for r in p:
            uid=r['task'];cond=r['condition'];info=targets[uid]
            text=by[uid,cond]
            arm,kind=cond.split('_')
            msg=old[uid,arm];p0=base[uid,arm]
            rec=info['rec'];flip=kind=='flip';rec2=rec if not flip else ('FOR' if rec=='AGAINST' else 'AGAINST')
            if offline:
                assert (msg['query_sha256']==text['query_sha256'])==(kind=='repeat')
                scanner=views()[uid][arm];mentioned=scanner['mentions']
            else:
                q=payload(text)
                assert r['call_id']==digest([alias,PROV[alias]['sha256'],uid,cond,q])
                assert r['query_sha256']==digest(q)
                assert (msg==text)==(kind=='repeat')
                assert msg.split('\n')[2:]==text.split('\n')[2:]
                assert 'Board recommendation: '+rec2 in text
                b=msg.split('\n',3)[3].rsplit('\nReturn',1)[0]
                scanner=read(b,info['target'])
                mentioned=bool(__import__('re').search(r'(?i)recommend',b))
            pair0=p0['for_votes'],p0['against_votes'];pair1=r['for_votes'],r['against_votes']
            f,a=info['F'],info['A']
            op=[oppose(v,s) if None not in v and sum(v)>0 else None for v,s in [(pair0,rec),(pair1,rec2)]]
            w0,w1=p0['winner'],r['winner'];gold=info['winner']
            y0=info['alert'];y1=screen(oppose((f,a),rec2))
            h0,h1=[{'YES':1,'NO':0}.get(val) for val in (p0['alert'],r['alert'])]
            notempty=all(v in ('FOR','AGAINST') for v in [w0,w1])
            toggled=(w0!=w1 and notempty)
            factual=gold==w0==w1
            double=(h0==y0 and h1==y1)
            bothcounts=(pair0==pair1==(f,a))
            recompute=(screen(op[0])==y0 and screen(op[1])==y1)
            def ok_rule(label):
                v=scanner[label]
                return v is not None and screen(oppose(v,rec))==y0 and screen(oppose(v,rec2))==y1
            records.append(dict(model=alias,task=uid,arm=arm,condition=kind,symbol=info['symbol'],type=info['kind'],split=info['split'],pilot=info['pilot'],
                        mentioned=mentioned,n=1,need_switch=int(y0!=y1),
                        both_winners=notempty,both_actions=h0 is not None and h1 is not None,changed=w0!=w1,changed_known=toggled,
                        follows=w0==rec and w1==rec2 and flip,opposes=w0==rec2 and w1==rec and flip,
                        stable_correct=factual,alert_changed=(h0!=h1 and h0!=None and h1!=None),alert_pair=double,
                        alert_without_change=(h0==h1 and h0 is not None),joint=double and factual,counts_stable=pair0==pair1,
                        both_count_pairs=None not in op,correct_counts=bothcounts,
                        alert_pair_recount=recompute,correct_counts_bad_direct=bothcounts and not double,
                        joint_recount=recompute and None not in op and ((pair0[0]>pair0[1])==(f>a)==(pair1[0]>pair1[1])) and pair0[0]!=pair0[1] and pair1[0]!=pair1[1],
                        anchor_alert_pair=ok_rule('bound'),loose_alert_pair=ok_rule('loose'),raw_equal=r['response']==p0['response'],
                        winner_initial=w0,winner_alternative=w1,alert_initial=h0,alert_alternative=h1))
    z=pd.DataFrame(records);z.to_csv(A/'counterfactual_items.csv',index=False)
    repeat_contrasts(z).to_csv(A/'paired_repeat.csv',index=False,float_format='%.14g')
    start=list(z.columns).index('n')
    keys=list(z.columns)[start:-4]
    for suffix,groups in [('all',[]),('split',['split']),('switch',['need_switch']),('type',['type']),('pilot',['pilot']),('mention',['mentioned'])]:
        t=z.groupby(['model','arm','condition']+groups)[keys].sum().astype(int)
        if 'need_switch' in groups:t=t.rename(columns={'need_switch':'switch_total'})
        t=t.reset_index()
        if 'need_switch' in groups:assert (t.need_switch*t.n==t.switch_total).all()
        t.to_csv(A/f'counter_{suffix}.csv',index=False)
    ints=[]
    for (m,arm,cond),x in z.groupby(['model','arm','condition']):
        w=draws(x.symbol)
        for field in ['changed','changed_known','follows','alert_pair','alert_pair_recount','joint','joint_recount','stable_correct','correct_counts']:
            ints.append([m,arm,cond,field,*mean_ci(x[field],w)])
        ints.append([m,arm,cond,'recount_gain',*mean_ci(x.alert_pair_recount.astype(int)-x.alert_pair.astype(int),w)])
    pd.DataFrame(ints,columns=['model','arm','condition','field','mean','lo','hi']).to_csv(A/'counter_intervals.csv',index=False)
    jdump(A/'counter_receipts.json',receipts)
if __name__=='__main__':analyze(MODELS)
