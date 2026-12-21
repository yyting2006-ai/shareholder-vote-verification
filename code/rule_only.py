"""Reference-free numerical controls on complete 8-K text. No LLM inputs or outputs required."""
from filings import D,DATA,lines,records,jdump,writecsv,sha
from readout import read,screen,oppose
from collections import Counter,defaultdict
import json
def verify_root(path,offline=False):
    cases=lines(path/'items.jsonl')
    if offline:
        from features import views
        v=views()
    else:ev=json.loads((path/'evidence.json').read_bytes())
    out=[]
    for x in cases:
        k=x['task'];z=v[k]['full'] if offline else read(ev[k]['full'],x['target'])
        for policy in ['bound','loose']:
            pair=z[policy];d=oppose(pair,x['rec']);a=screen(d);y=x['alert']
            out.append(dict(task=x['task'],symbol=x['symbol'],kind=x['kind'],year=x['year'],split=x['split'],policy=policy,
                  f=pair[0] if pair else None,a=pair[1] if pair else None,actual=y,found=int(pair is not None),
                  exact=int(pair==(x['F'],x['A'])),action=a,positive=int(a==1),
                  fn=int(y==1 and a!=1),fp=int(y==0 and a==1),silent_error=int(a!=1 and y==1 or y==0 and a==1)))
    return out
def run(offline=False):
    import pandas as pd
    z=pd.DataFrame(verify_root(DATA,offline)+verify_root(D/'external',offline))
    z.to_csv(D/'analysis/rule_items.csv',index=False)
    p=z.groupby(['split','policy']).agg(n=('task','size'),firms=('symbol','nunique'),actual=('actual','sum'),found=('found','sum'),
      pairs=('exact','sum'),positive=('positive','sum'),miss=('fn','sum'),fp=('fp','sum'))
    p['cost100']=100*(p.miss*5+p.fp)/p.n
    p.to_csv(D/'analysis/rules.csv')
    print(p.to_string())
    print('Check nonmatching rules',z[(z.exact==0)&(z.found==1)].task.unique())
if __name__=='__main__':run()
