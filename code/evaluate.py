"""Join response records after verifying checksums. No reference values are passed to readout.py."""
from pathlib import Path
import json,sys
from collections import Counter,defaultdict
import pandas as pd
import numpy as np
from filings import D,DATA,lines,writecsv,jdump,sha
from generate import digest,payload,valid,PROV
from readout import verified,paired
A=D/'analysis';A.mkdir(exist_ok=True)
MODELS=list(PROV)
def publicout(items,arms):
    return pd.DataFrame(items)[['task','symbol','year','kind','meeting','split','rec','F','A','winner','dissent','alert','pilot','sibling']].rename(
        columns={'winner':'truth','alert':'truth_alert','F':'true_F','A':'true_A'})
def flatten(models=MODELS):
    rows=[];receipts=[]
    items=lines(DATA/'items.jsonl');refs=publicout(items,{})
    inputs=lines(DATA/'inputs.jsonl')
    byq={(x['task'],x['condition']):x['prompt'] for x in inputs}
    bytask={i['task']:i for i in items}
    for model in models:
        z=lines(D/'predictions'/(model+'.jsonl'))
        assert len(z)==len(inputs)==len({x['call_id'] for x in z}) and {(i['task'],i['condition']) for i in z}==set(byq)
        for x in z:
            uid=x['task'];cond=x['condition'];t=bytask[uid]
            msg=byq[uid,cond];req=payload(msg)
            assert digest([model,PROV[model]['sha256'],uid,cond,req])==x['call_id']
            assert digest(req)==x['query_sha256'] and x['model']==model
            try:original=json.loads(x['response'])
            except ValueError:original={}
            assert valid(original)==x['parse_ok']
            if x['parse_ok']:assert all(x[k]==original[k] for k in original)
            y={k:x[k] for k in ['model','task','condition','call_id','parse_ok','finish','winner','for_votes','against_votes','alert']}
            y.update(prompt_tokens=x['usage']['prompt_tokens'],generation_tokens=x['usage']['completion_tokens'])
            # Only the full condition feeds the operational screen.
            if cond=='full':
                text=msg.split('Voting report (Form 8-K, Item 5.07) | ',1)[1].split('\n',1)[1].rsplit('\nReturn winner',1)[0]
                y.update(verified(text,t['target'],t['rec'],x['for_votes'],x['against_votes'],x['alert'],x['winner']))
            if cond=='sibling':
                donor=bytask[t['sibling']]
                y.update(donor_pair=int((x['for_votes'],x['against_votes'])==(donor['F'],donor['A'])),
                         donor_winner=donor['winner'],donor_kind=donor['kind'])
            rows.append(y)
        receipts.append({'model':model,'sha256':sha((D/'predictions'/(model+'.jsonl')).read_bytes()),'valid_json':sum(x['parse_ok'] for x in z),
             'finished':dict(Counter(r['finish'] for r in z)),'n':len(z),'prompt_tokens':sum(x['usage']['prompt_tokens'] for x in z),
             'generated_tokens':sum(x['usage']['completion_tokens'] for x in z),'first_time':z[0]['time_utc'],'last_time':z[-1]['time_utc']})
    out=pd.DataFrame(rows).merge(refs,how='left',validate='many_to_one',on='task')
    out['explicit']=out.winner.isin(['FOR','AGAINST']).astype(int)
    out['right']=(out.winner==out.truth).astype(int)
    out['wrong']=out.explicit-out.right
    out['with_board']=(out.winner==out.rec).astype(int)
    out['counters']=(out.truth!=out.rec).astype(int)
    out['exact']=((out.for_votes==out.true_F)&(out.against_votes==out.true_A)).astype(int)
    out['correct_alert']=(out.alert.map({'YES':1,'NO':0})==out.truth_alert).astype(int)
    out['any_counts']=(out.for_votes.notna()|out.against_votes.notna()).astype(int)
    out['both_counts']=(out.for_votes.notna()&out.against_votes.notna()).astype(int)
    out['true_flag_given_exact']=out.correct_alert*out.exact
    out['contradicts_counts']=out.explicit*((out.for_votes>out.against_votes)&(out.winner=='AGAINST')|(out.for_votes<out.against_votes)&(out.winner=='FOR')).astype(int)
    out['invalid']=(~out.parse_ok).astype(int)
    out['denominator']=1
    return out,receipts
def main():
    out,receipts=flatten()
    by=['denominator','explicit','right','wrong','with_board','counters','exact','correct_alert','any_counts','both_counts','true_flag_given_exact','contradicts_counts','invalid','donor_pair']
    out.to_csv(A/'scored.csv',index=False,float_format='%.16g')
    out[out.condition=='full'].to_csv(A/'filings.csv',index=False,float_format='%.16g')
    for suffix,keys in [('all',[]),('split',['split']),('year_kind',['year','kind']),('opposite',['counters']),('type',['kind'])]:
        out.groupby(['model','condition']+keys)[by].sum().astype(int).reset_index().to_csv(A/f'performance_{suffix}.csv',index=False)
    jdump(A/'inference_receipts.json',receipts)
    print(receipts)
if __name__=='__main__':main()
