"""Replay the earlier-trained queue on the outside cohort, then score alternate requests."""
from evaluate import *
from extra import X,Y,request2,parse2
from decisions import numerical,train,signals,replay,describe,SCREENS,BUDGETS
from resample import risk_intervals
def ext(models,folder=X,label='external',offline=False):
    X=folder
    x=lines(X/'items.jsonl')
    if offline:
        from features import check,view_score
        q={r['task']:None for r in x}
    else:
        q={r['task']:r['prompt'] for r in lines(X/'inputs.jsonl')}
        ev=json.loads((X/'evidence.json').read_bytes())
    meta=publicout(x,{})
    early0=pd.read_csv(A/'filings.csv')
    out=[];vals=[];curves=[];logs=[]
    for alias in models:
        z=check(label,alias) if offline else lines(X/(alias+'.jsonl'))
        assert len(z)==len(q)==len({r['call_id'] for r in z}) and set(q)=={r['task'] for r in z}
        logs.append(dict(model=alias,requests=len(z),valid=sum(r['parse_ok'] for r in z),sha256=sha((X/(alias+'.jsonl')).read_bytes())))
        for r in ([] if offline else z):
            uid=r['task'];query=payload(q[uid])
            assert digest(query)==r['query_sha256'] and r['call_id']==digest([alias,PROV[alias]['sha256'],uid,'full',query])
            assert r['condition']=='full' and r['model']==alias
            try: obj=json.loads(r['response'])
            except ValueError: obj=None
            assert valid(obj)==r['parse_ok']
            assert all(r[k]==(obj[k] if r['parse_ok'] else None) for k in ['alert','winner','for_votes','against_votes'])
        df=pd.DataFrame(z).merge(meta,on='task',how='left',validate='one_to_one')
        a=[]
        for r in z:
            case=next(t for t in x if t['task']==r['task'])
            if offline:
                a.append(dict(task=case['task'],**view_score(r,case['rec'])))
                continue
            passage=ev[case['task']]['full']
            assert passage in q[case['task']]
            a.append(dict(task=case['task'],**verified(passage,case['target'],case['rec'],r['for_votes'],r['against_votes'],r['alert'],r['winner'])))
        df=df.merge(pd.DataFrame(a),on='task',validate='one_to_one')
        df['exact']=((df.for_votes==df.true_F)&(df.against_votes==df.true_A)).astype(int)
        df['right']=(df.winner==df.truth).astype(int)
        df['explicit']=df.winner.isin(['FOR','AGAINST']).astype(int)
        test=numerical(df)
        early=numerical(early0[(early0.split=='earlier')&(early0.model==alias)])
        assert set(test.symbol).isdisjoint(early.symbol)
        test['p_all']=train(early,test)[0]
        test['p_rules']=train(early,test,True)[0]
        out.append(test.drop(columns=['response','usage','timings']))
        for p in SCREENS:
            vals.append(dict(model=alias,policy=p,**describe(test,p)))
            ss=signals(test,p,test.p_rules.to_numpy() if p in ('loose','anchor','always','never') else test.p_all.to_numpy())
            for order in ['uniform','empty','risk','oracle']:
                for b in BUDGETS:
                    curves.append(dict(model=alias,policy=p,queue=order,cap=b,**replay(ss,order,b)))
    df=pd.concat(out,ignore_index=True)
    df.to_csv(A/(label+'_scored.csv'),index=False)
    pd.DataFrame(vals).to_csv(A/(label+'_portfolio.csv'),index=False)
    pd.DataFrame(curves).to_csv(A/(label+'_curves.csv'),index=False)
    risk_intervals(df,prefix=label+'_',cohort=label)
    jdump(A/(label+'_receipt.json'),logs)
def alternate_score(models,offline=False):
    x={i['task']:i for i in lines(DATA/'items.jsonl')}
    if offline:
        from features import check,reqmap
        q=reqmap()['sensitivity']
    else:
        inputs=lines(Y/'inputs.jsonl');q={(r['task'],r['condition']):request2(r) for r in inputs}
    out=[];logs=[]
    for alias in models:
        z=check('sensitivity',alias) if offline else lines(Y/(alias+'.jsonl'))
        assert len(z)==len(q)==len({(r['task'],r['condition']) for r in z})
        logs.append(dict(model=alias,requests=len(z),sha256=sha((Y/(alias+'.jsonl')).read_bytes())))
        for r in z:
            uid=r['task'];c=r['condition'];ref=x[uid];prompt=q[uid,c]
            if not offline:assert r['call_id']==digest([alias,PROV[alias]['sha256'],uid,c,prompt])
            assert r['model']==alias
            st,f,b=parse2(r['response'])
            assert (st,f,b)==(r['status'],r['for_votes'],r['against_votes'])
            d=(b if ref['rec']=='FOR' else f)/(b+f) if st=='pair' else None
            pred=int(d is not None and d>.30);y=ref['alert']
            out.append(dict(model=alias,task=uid,symbol=ref['symbol'],kind=ref['kind'],condition=c,status=st,F=f,A=b,valid_pair=int(st=='pair'),
                           missing=int(st=='missing'),malformed=int(st=='malformed'),exact=int((f,b)==(ref['F'],ref['A'])),action=pred,
                           wrong=int(st=='pair' and (f,b)!=(ref['F'],ref['A'])),fn=(1-pred)*y,fp=pred*(1-y),n=1,
                           loss=5*(1-pred)*y+pred*(1-y)))
    df=pd.DataFrame(out)
    df.to_csv(A/'alternative_items.csv',index=False)
    metrics=df.groupby(['model','condition'])[['n','valid_pair','missing','malformed','exact','wrong','fn','fp','loss']].sum().reset_index()
    metrics.loc[metrics.condition!='full',['fn','fp','loss']]=np.nan
    metrics['loss100']=100*metrics.loss/metrics.n
    metrics.to_csv(A/'alternative.csv',index=False)
    jdump(A/'alternative_receipt.json',logs)
if __name__=='__main__':
    if '--mid' in sys.argv:ext(MODELS,D/'mid','mid')
    elif '--reserve' in sys.argv:ext(MODELS,D/'reserve','reserve')
    else:
        ext(MODELS);alternate_score(MODELS)
