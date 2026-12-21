"""Derive de-identified categorical logs for the institutional comparisons.
Use --build only with the original local research tree. Default starts at derived files.
"""
from filings import *
import numpy as np
import pandas as pd
A=D/'analysis';A.mkdir(exist_ok=True)
X=DATA/'legacy';X.mkdir(exist_ok=True)
def build():
    based=D.parent/'exp'
    manifest={}
    def data(path):
        f=based/path;manifest[str(path)]=sha(f.read_bytes())
        return records(f) if f.suffix=='.csv' else lines(f)
    un=data('runs/real/calls.csv')
    assert len(un)==1248
    a=[{k:x[k] for k in ['decision_id','sample','model','language','arm','card_method','card_class','date_exact','parse_ok']}
       for x in un if x['bracket_present']=='1' and x['modality']=='recorded']
    assert len(a)==768
    writecsv(X/'source.csv',a)
    rows=[]
    for name,path in [('court','cross_source_20261117'),('un','fresh_validation_20261117'),('un2','fresh_validation_20261117/repair_followup')]:
        seq=data(path+'/runs/main/scoring/scored_rows.jsonl')
        for z in seq:
            key='unanimity' if name=='court' else 'method'
            metrics=z['metrics']
            rows.append(dict(sample=name,decision=z.get('case_id',z.get('decision_id')),model=z['model'],
                    language=z['language'],condition=z['condition'],arm=z['arm'],gold=z.get('gold_unanimity',z.get('gold_mode')),
                    field=z['card_mode'],card_correct=metrics['card_supported_correct_'+key],lead_correct=metrics['lead_supported_correct_'+key],
                    lead_unsupported=metrics['lead_unsupported_assertion'],card_unsupported=metrics['card_unsupported_assertion'],source_id=z['input_id']))
    writecsv(X/'reports.csv',rows)
    nat=data('review_nli/cards.jsonl')
    writecsv(X/'evidence.csv',[{k:v for k,v in x.items() if k!='question'} for x in nat])
    jdump(X/'origin.json',manifest)
def paired(y):
    y=np.asarray(y,float);idx=np.random.default_rng(20261217).integers(0,len(y),(10000,len(y)))
    return [float(y.mean()),*map(float,np.quantile(y[idx].mean(1),[.025,.975]))]
def compute():
    d=pd.read_csv(X/'source.csv')
    d['wrong']=(d.card_class=='false').astype(float)
    assert set(d.arm)==set('ABCDE') and d.decision_id.nunique()==48
    counts=d.groupby(['sample','arm','card_class']).size().unstack(fill_value=0)
    counts.to_csv(A/'old_cues.csv')
    results={}
    for sample,ref in [('primary','B'),('replication','D')]:
        z=d[d['sample']==sample].groupby(['decision_id','arm']).wrong.mean().unstack()
        assert z.shape==(24,4)
        results[sample]=paired(z.A-z[ref])
    reports=pd.read_csv(X/'reports.csv')
    assert not reports.duplicated(['sample','decision','model','language','condition','arm']).any()
    c=reports[reports['sample']=='court']
    g=c[(c.condition=='current_record') & (c.arm=='fieldbound')]
    assert len(g)==128 and g.decision.nunique()==32
    assert (g[g.field!='unknown'].gold==g[g.field!='unknown'].field).all()
    tab=g.groupby(['model','gold']).card_correct.agg(['size','sum'])
    assert list(tab['sum'])==[12,32,12,32]
    results['court_selection']=tab.reset_index().to_dict('records')
    # Bootstrap judgments within outcome stratum, preserving the balanced design.
    q=g.groupby(['decision','gold']).card_correct.mean().reset_index()
    seed=np.random.default_rng(20261217)
    for tag in ['unanimous','divided']:
        w=q[q.gold==tag].card_correct.values
        m=seed.choice(w,(10000,len(w))).mean(1)
        if tag=='unanimous':u=m
        else:other=m
    results['court_visible_share']=[32/44,*map(float,np.quantile(u/(u+other),[.025,.975]))]
    for name,control,request in [('un','fb','fb_required_fields'),('un2','clean_public_input','clean_required_fields')]:
        s=reports[(reports['sample']==name)&(reports.condition=='current_record')]
        for model,x in s.groupby('model'):
            v=x.groupby(['decision','arm']).lead_correct.mean().unstack()
            p=x.pivot(index=['decision','language'],columns='arm',values='field')
            assert p[control].equals(p[request])
            results[f'{name}_{model}_leads']={'n':len(p),'base':int(v[control].sum()*2),'required':int(v[request].sum()*2),'effect':paired(v[request]-v[control])}
    f=reports.groupby(['sample','model','condition','arm']).agg(n=('decision','size'),n_events=('decision','nunique'),card=('card_correct','sum'),
           lead=('lead_correct','sum'),unsupported_card=('card_unsupported','sum'),unsupported_lead=('lead_unsupported','sum')).reset_index()
    f.to_csv(A/'old_fields.csv',index=False)
    nat=pd.read_csv(X/'evidence.csv')
    assert len(nat)==448
    n=nat.groupby(['cohort','family','model','condition','forced'])[['availability','candidate','nli']].sum()
    n.to_csv(A/'old_gates.csv')
    for condition,label in [('current_excerpt','current'),('other_excerpt','other'),('cover','cover'),('forced','forced')]:
        s=nat[nat.forced] if label=='forced' else nat[(nat.condition==condition)&(~nat.forced)]
        results['excerpts_'+label]=dict(n=len(s),**s[['availability','candidate','nli']].sum().astype(int).to_dict())
    assert results['excerpts_current']['candidate']==114 and results['excerpts_other']['availability']==46
    assert results['un_deepseek-chat_leads']['base']==51
    jdump(A/'mechanisms.json',results)
    print(json.dumps(results,ensure_ascii=False))
if __name__=='__main__':
    if '--build' in sys.argv:build()
    compute()
