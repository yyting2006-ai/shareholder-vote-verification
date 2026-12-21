"""A second implementation of the main scoring join. Uses only document-derived features.
All numerical membership tests are made on the logged set of adjacent cell pairs. The
original evaluator in evaluate.py rebuilds those features from the actual passage.
"""
from filings import D,DATA,jdump,lines,sha
from features import views,reqmap,view_score,check
from collections import Counter
import pandas as pd
import numpy as np
from evaluate import A,MODELS,publicout
def main_scores(models=MODELS):
    gold=lines(DATA/'items.jsonl')
    refs=publicout(gold,{})
    members={r['task']:r for r in gold}
    obs=[];receipts=[]
    for tag in models:
        raw=check('predictions',tag)
        for r in raw:
            k=r['task'];g=members[k];cond=r['condition']
            z={name:r[name] for name in ('model','task','condition','call_id','parse_ok','finish','winner','for_votes','against_votes','alert')}
            z['prompt_tokens']=r['usage']['prompt_tokens']
            z['generation_tokens']=r['usage']['completion_tokens']
            if cond=='full':
                z.update(view_score(r,g['rec']))
            elif cond=='sibling':
                s=members[g['sibling']]
                z.update(donor_pair=int(s['F']==r['for_votes'] and s['A']==r['against_votes']),donor_winner=s['winner'],donor_kind=s['kind'])
            obs.append(z)
        receipts.append(dict(model=tag,sha256=sha((D/'predictions'/(tag+'.jsonl')).read_bytes()),valid_json=sum(x['parse_ok'] for x in raw),
              finished=dict(Counter(x['finish'] for x in raw)),n=len(raw),prompt_tokens=sum(x['usage']['prompt_tokens'] for x in raw),
              generated_tokens=sum(x['usage']['completion_tokens'] for x in raw),first_time=raw[0]['time_utc'],last_time=raw[-1]['time_utc']))
    f=pd.DataFrame(obs).merge(refs,how='left',on='task',validate='many_to_one')
    f['explicit']=f.winner.isin(('FOR','AGAINST')).astype(int)
    f['right']=f.winner.eq(f.truth).astype(int)
    f['wrong']=f.explicit-f.right
    f['with_board']=f.winner.eq(f.rec).astype(int)
    f['counters']=f.truth.ne(f.rec).astype(int)
    f['exact']=(f.true_A.eq(f.against_votes)&f.true_F.eq(f.for_votes)).astype(int)
    f['correct_alert']=((f.alert=='YES')&f.truth_alert.eq(1)|(f.alert=='NO')&f.truth_alert.eq(0)).astype(int)
    f['any_counts']=f[['for_votes','against_votes']].notna().any(axis=1).astype(int)
    f['both_counts']=f[['for_votes','against_votes']].notna().all(axis=1).astype(int)
    f['true_flag_given_exact']=f.exact*f.correct_alert
    f['contradicts_counts']=((f.winner=='AGAINST')&(f.for_votes>f.against_votes)|(f.winner=='FOR')&(f.against_votes>f.for_votes)).astype(int)
    f['invalid']=(~f.parse_ok).astype(int);f['denominator']=1
    return f,receipts
def score(from_text=False):
    if from_text:
        from evaluate import flatten
        x,log=flatten()
    else:
        x,log=main_scores()
    x.to_csv(A/'scored.csv',index=False,float_format='%.16g')
    x[x.condition=='full'].to_csv(A/'filings.csv',index=False,float_format='%.16g')
    vals=['denominator','explicit','right','wrong','with_board','counters','exact','correct_alert','any_counts','both_counts','true_flag_given_exact','contradicts_counts','invalid','donor_pair']
    for name,group in [('all',[]),('split',['split']),('year_kind',['year','kind']),('opposite',['counters']),('type',['kind'])]:
        # For the split by opposition, counters is both a key and a count in the
        # frozen export. Preserve the grouping indicator and name the sum explicitly.
        v=x.groupby(['model','condition']+group)[vals].sum().astype(int)
        if 'counters' in group:v=v.rename(columns={'counters':'opposed_total'})
        v=v.reset_index()
        if 'counters' in group:assert (v.counters*v.denominator==v.opposed_total).all()
        v.to_csv(A/f'performance_{name}.csv',index=False)
    jdump(A/'inference_receipts.json',log)
    print('Scored',len(x),'records including',int(x.invalid.sum()),'invalid responses',flush=True)
def inventory():
    sizes=pd.read_csv(DATA/'passage_sizes.csv').set_index('task')
    z=[]
    for base in (DATA,D/'external'):
        for v in lines(base/'items.jsonl'):
            f=sizes.loc[v['task']]
            r={k:v[k] for k in ('task','meeting','date','dissent','vote_url','vote_acc','rec','F','A','proxy_url')}
            r.update(tokens=f.words,large_numbers=f.numerical);z.append(r)
    return pd.read_csv(A/'rule_items.csv').merge(pd.DataFrame(z),how='left',on='task',validate='many_to_one')
def verify_text(models):
    from evaluate import flatten
    import rule_only,gaps
    for m in models:
        x,l=main_scores([m]);y,t=flatten([m])
        pd.testing.assert_frame_equal(x,y,check_exact=True);assert l==t
        print('Main records agree with reference scoring from the original text',m,len(x),flush=True)
    for base in (DATA,D/'external'):
        assert rule_only.verify_root(base)==rule_only.verify_root(base,True)
    pd.testing.assert_frame_equal(inventory(),gaps.load(),check_exact=True)
    print('All text-only and numeric-only comparisons agree',flush=True)
if __name__=='__main__':
    import sys
    if '--verify-text' in sys.argv:
        verify_text([k for k in sys.argv[1:] if k in MODELS] or MODELS)
    else:score('--from-text'in sys.argv)
