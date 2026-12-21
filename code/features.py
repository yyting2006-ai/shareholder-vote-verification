"""Build a numerical view of the reader for replication without the original filing text.
No predicted responses are needed to create this representation. Run after reconstruct.py.
"""
from filings import D,DATA,lines,records,save,writecsv,sha
from readout import NUM,integer,gap_is_column,read,verified,paired,oppose
from generate import PROV,digest,payload
from extra import request2
from decision_probe import request
from pathlib import Path
from collections import Counter
import sys,json,re
from functools import lru_cache
SOURCES={'predictions':('data',6143),'external':('external',190),'sensitivity':('sensitivity',1027),
         'intervention':('intervention',2542),'reserve':('reserve',376),'decision':('decision',1125),'mid':('mid',377)}
INDEX=DATA/'request_hashes.csv';FEATURES=DATA/'reader_features.jsonl'
def prepare():
    reqs=[];scans=[]
    for src,(name,n) in SOURCES.items():
        rows=lines(D/name/'inputs.jsonl');assert len(rows)==n,(src,len(rows),n)
        for x in rows:
            msg=x['prompt'];uid=x['task'];c=x['condition']
            q=request2(x) if src=='sensitivity' else request(msg) if src=='decision' else payload(msg)
            reqs.append(dict(source=src,task=uid,condition=c,query_sha256=digest(q),
               **{alias:digest([alias,config['sha256'],uid,c,q]) for alias,config in PROV.items()}))
    assert len(reqs)==len({(x['source'],x['task'],x['condition']) for x in reqs})
    for base in [DATA,D/'external',D/'reserve',D/'mid']:
        obj=json.loads((base/'evidence.json').read_bytes())
        for e in lines(base/'items.jsonl'):
            uid=e['task'];target=e['target'];text=obj[uid]['full']
            positions=list(NUM.finditer(text))
            nums=sorted({(integer(a[0]),integer(b[0])) for a,b in zip(positions,positions[1:]) if gap_is_column(text[a.end():b.start()])})
            assert all(paired(text,j) for j in nums)
            field=dict(task=uid,adjacent=nums)
            for arm in (['full','focus'] if base==DATA else ['full']):
                text=obj[uid][arm];r=read(text,target)
                field[arm]=dict(**r,mentions=bool(re.search(r'(?i)recommend',text)))
            scans.append(field)
    assert len(scans)==2002 and len({e['task'] for e in scans})==2002
    for path in [INDEX,FEATURES]:
        if path.exists():print('Checking existing',path.name)
    if not INDEX.exists():writecsv(INDEX,reqs)
    else:assert records(INDEX)==reqs
    if not FEATURES.exists():save(FEATURES,scans)
    else:assert lines(FEATURES)==json.loads(json.dumps(scans))
    print(len(reqs),'distinct task conditions per model',len(scans),'numeric reader views',flush=True)
@lru_cache(maxsize=1)
def views():
    out={}
    for z in lines(FEATURES):
        z['adjacent']=set(tuple(p) for p in z['adjacent'])
        for arm in ['full','focus']:
            if arm not in z:continue
            for key in ['loose','bound']:
                if z[arm][key] is not None:z[arm][key]=tuple(z[arm][key])
        out[z['task']]=z
    assert len(out)==2002
    return out
@lru_cache(maxsize=1)
def reqmap():
    out={s:{} for s in SOURCES}
    for r in records(INDEX):
        s=r['source'];k=(r['task'],r['condition'])
        assert k not in out[s]
        out[s][k]=r
    assert all(len(out[s])==SOURCES[s][1] for s in out)
    return out
def view_score(r,rec):
    # Independent replay of readout.verified using only proposal-specific derived features.
    v=views()[r['task']];h=v['full']
    f,a=r['for_votes'],r['against_votes']
    pred=(f,a) if isinstance(f,int) and isinstance(a,int) and min(f,a)>=0 and f+a else None
    loose,anchor=h['loose'],h['bound'];present=pred if pred in v['adjacent'] else None
    same=pred if pred==anchor else None
    rates=dict(reported=pred,literal=present,anchor=anchor,loose=loose,agreed=same,rescue=anchor or present)
    res={k+'_rate':oppose(j,rec) for k,j in rates.items()}
    res.update(direct={'YES':1,'NO':0}.get(r['alert']),winner_prior=int(r['winner']==rec) if r['winner'] in ('FOR','AGAINST') else None,
       bound_match=same is not None,bound_found=anchor is not None,hits=h['n_anchors'],scope_hits=h['n_scope'],numeric_rows=h['n_rows'],
       pair_seen=present is not None,pair_valid=pred is not None,anchor_F=anchor and anchor[0],anchor_A=anchor and anchor[1],loose_F=loose and loose[0],loose_A=loose and loose[1])
    return res
def check(src,alias):
    from generate import valid
    from extra import parse2
    from decision_probe import valid as decision_valid
    queries=reqmap()[src]
    entries=lines(D/src/(alias+'.jsonl'))
    assert len(entries)==len(queries)==len({v['call_id'] for v in entries})
    assert set(queries)=={(v['task'],v['condition']) for v in entries}
    for item in entries:
        key=(item['task'],item['condition'])
        ref=queries[key]
        assert item['model']==alias and item['call_id']==ref[alias]
        u=item['usage'];assert u['prompt_tokens']+u['completion_tokens']==u['total_tokens']
        if src=='sensitivity':
            assert parse2(item['response'])==(item['status'],item['for_votes'],item['against_votes'])
            continue
        assert item['query_sha256']==ref['query_sha256']
        try:v=json.loads(item['response'])
        except ValueError:v=None
        ok=(decision_valid if src=='decision' else valid)(v)
        assert ok==item['parse_ok'],key
        if ok:assert all(item[k]==t for k,t in v.items()),key
    return entries
def validate():
    rows=[]
    for s in SOURCES:
        for alias in PROV:
            out=check(s,alias);z=D/s/(alias+'.jsonl')
            rows.append(dict(sample=s,model=alias,requests=len(out),malformed=sum(int(x.get('status')=='malformed' or x.get('parse_ok')==False) for x in out),
                       n_input=sum(x['usage']['prompt_tokens'] for x in out),n_output=sum(x['usage']['completion_tokens'] for x in out),sha256=sha(z.read_bytes())))
    writecsv(D/'analysis'/'all_requests.csv',rows)
    print('Audited',sum(r['requests'] for r in rows),'responses',sum(r['malformed'] for r in rows),'format failures')
if __name__=='__main__':
    if '--prepare' in sys.argv:prepare()
    else:validate()
