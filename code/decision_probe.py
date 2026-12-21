"""Isolated decisions under progressively precomputed inputs. Disjoint from the operating task."""
import generate as runtime
from filings import *
from generate import PROV,stamp,digest
from decimal import Decimal
from pathlib import Path
Z=D/'decision';Z.mkdir(exist_ok=True)
CATEGORIES=['YES','NO','UNKNOWN']
FORM={"type":"object","properties":{"alert":{"type":"string","enum":CATEGORIES}},"required":["alert"],"additionalProperties":False}
SYS=("Decide whether the proposal warrants follow-up. Alert YES when the percentage of votes opposing the board is strictly greater than 30%. "
     "Otherwise alert NO. If there is insufficient information, respond UNKNOWN. Votes opposing the board are the AGAINST votes when the board recommends FOR "
     "and the FOR votes when it recommends AGAINST. The denominator is FOR plus AGAINST. Return only the alert field.")
def request(s):
    return dict(messages=[dict(role='system',content=SYS),dict(role='user',content=s)],seed=20261217,temperature=0.0,
        max_tokens=32,stream=False,response_format={'type':'json_schema','json_schema':{'name':'decision','strict':True,'schema':FORM}})
def valid(a):
    return isinstance(a,dict) and set(a)=={'alert'} and a['alert'] in CATEGORIES
def material():
    queries=[]
    for info in lines(DATA/'items.jsonl'):
        if info['split']!='later':continue
        f,a,b=info['F'],info['A'],info['rec'];n=f+a;u=a if b=='FOR' else f
        value=f'{Decimal(100*u)/Decimal(n):.4f}'
        assert (Decimal(value)>30)==bool(info['alert']) and Decimal(value)!=30
        records={'raw':f'Board recommendation: {b}.\nVotes FOR: {f:,}.\nVotes AGAINST: {a:,}.',
                 'opposition':f'Votes opposing the board: {u:,}.\nTotal FOR plus AGAINST: {n:,}.',
                 'percent':f'Percentage of votes opposing the board: {value}%.'}
        for label,text in records.items():queries.append(dict(task=info['task'],condition=label,prompt=text))
    assert len(queries)==1125
    return queries
def run():
    locked=json.loads((D/'protocol/decision_lock.json').read_bytes())
    for k,h in locked['files'].items():assert sha((D/k).read_bytes())==h,k
    qs=material();assert qs==lines(Z/'inputs.jsonl')
    bundle=runtime.SCHEMA,runtime.valid,runtime.payload
    runtime.SCHEMA,runtime.valid,runtime.payload=FORM,valid,request
    try:
        for alias in sys.argv[1:] or PROV:
            for slots in [8,4,2,1]:
                try:
                    runtime.execute(alias,qs,Z,slots);break
                except Exception as e:
                    print(str(e)[:210],flush=True)
                    if slots==1:raise
            p=lines(Z/(alias+'.jsonl'));assert len(p)==len(qs)==len({i['call_id'] for i in p})
            print(alias,'done',len(p),flush=True)
    finally:runtime.SCHEMA,runtime.valid,runtime.payload=bundle
if __name__=='__main__':
    if '--prepare' in sys.argv:save(Z/'inputs.jsonl',material())
    else:run()
