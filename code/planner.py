"""Build a single-file, offline reviewer and researcher's operating-cost calculator."""
from filings import *
from pathlib import Path
import csv,os,sys,json
from resolve import resolve
OUT=D/'tools';OUT.mkdir(exist_ok=True)
def dataset(final):
    cases=[]
    base=[DATA,D/'external',D/'reserve']+([D/'mid'] if final else [])
    lookup={t['task']:t for p in base for t in lines(p/'items.jsonl')}
    recs=lines(DATA/'candidate_pairs.jsonl')+(lines(D/'mid/candidate_pairs.jsonl') if final else [])
    for row in recs:
        t=lookup[row['task']]
        cands={(f,a):k for f,a,k in row['candidates']}
        nearest,_=resolve(cands,[])
        ix=list(cands).index(nearest) if nearest is not None else -1
        assert t['vote_url'].startswith('https://www.sec.gov/') and t['proxy_url'].startswith('https://www.sec.gov/')
        cases.append([t['split'],t['task'],t['rec'],t['F'],t['A'],list(cands),ix,t['vote_url'],t['proxy_url']])
    assert len(cases)==len(lookup)
    return cases
def build(final=True):
    template=(D/'code/planner.html').read_text(encoding='utf8')
    d=json.dumps(dataset(final),ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c').replace('>',r'\u003e')
    txt=template.replace('INSERT_RECORDS_HERE',d)
    name='Review_planner.html'
    (OUT/name).write_text(txt,encoding='utf8')
    print(name,len(txt))
if __name__=='__main__':build('--preview' not in sys.argv)
