"""Fetch the fixed frame's paired filings, never more than 2 requests/s.
Run: python code/collect.py --phase index | reports | proxies | all.
Set SEC_USER_AGENT to an organizational contact string before downloading.
"""
import argparse, os, sys, time, csv, json, hashlib, requests
from pathlib import Path
from datetime import datetime,timezone
from urllib.parse import quote
from collections import Counter,defaultdict

D=Path(__file__).resolve().parents[1]
raw=D/'raw'
raw.mkdir(exist_ok=True)
(D/'data').mkdir(exist_ok=True)
session=requests.Session()
ua=os.getenv('SEC_USER_AGENT','')
session.headers.update({'User-Agent':ua, 'Accept-Encoding':'gzip, deflate'})
last=0
errs=Counter()
def digest(b): return hashlib.sha256(b).hexdigest()
def download(url, path, js=False):
    global last
    f=raw/path
    if f.exists():return f.read_bytes()
    if not ua: raise SystemExit('Set a descriptive SEC_USER_AGENT with a research contact.')
    for trial in range(3):
        time.sleep(max(0,last+.52-time.monotonic()))
        last=time.monotonic()
        try:
            a=session.get(url,timeout=(9,26))
            code=a.status_code
            ok=a.ok and len(a.content)>500 and ((a.content.lstrip().startswith(b'{') and json.loads(a.content)) if js else b'<html' in a.content[:5500].lower())
            if ok:
                tmp=f.with_suffix(f.suffix+'.part')
                tmp.write_bytes(a.content)
                tmp.replace(f)
            rec=[datetime.now(timezone.utc).isoformat(),path,url,code,len(a.content),digest(a.content) if ok else '']
        except Exception as exc: code=type(exc).__name__;ok=False;rec=[datetime.now(timezone.utc).isoformat(),path,url,code,0,'']
        with (raw/'retrieval.csv').open('a',encoding='utf-8',newline='') as log: csv.writer(log).writerow(rec)
        if ok: return a.content
        if code in (403,429):
            print('SEC access limited, backing off',path,code,flush=True)
            time.sleep(20*(trial+1))
            if trial==2: raise SystemExit('No additional requests after restriction. Inspect access record.')
        if code in (404,410) or (trial>=1 and code==200): break
        time.sleep(1+trial*2)
    print('unavailable',path,code,flush=True);errs[code]+=1
    return None

def csvout(name,rows):
    if not rows:return
    with (D/'data'/name).open('w',encoding='utf-8',newline='') as out:
        w=csv.DictWriter(out,fieldnames=list(rows[0]))
        w.writeheader();w.writerows(rows)
def j(f):return json.loads(f.read_bytes())
def frame():
    tick=json.loads(download('https://www.sec.gov/files/company_tickers.json','company_tickers.json',True))
    idx={i['ticker']:i['cik_str'] for i in tick.values()}
    uni=(D/'protocol/universe.txt').read_text().split()
    ids={idx[s.replace('.','-')]:s for s in reversed(uni)}
    assert len(ids)==100
    older={'XOM':34088,'BLK':1364742}
    for key,cik in older.items(): ids[cik]=key
    return sorted(ids.items(),key=lambda i:(i[1],i[0]))
def index():
    summaries=[];cand=[];selected=[]
    for ix,(cik,s) in enumerate(frame()):
        name=f'CIK{cik:010d}.json'
        url='https://data.sec.gov/submissions/'
        dat=download(url+name,name,True)
        if not dat:continue
        info=json.loads(dat)
        assert int(info['cik'])==cik
        arrays=[info['filings']['recent']]
        for ext in info['filings']['files']:
            if ext['filingTo']>='2021-09-01' and ext['filingFrom']<='2026-12-15':
                res=download(url+ext['name'],ext['name'],True)
                if res:arrays.append(json.loads(res))
        entries={}
        for a in arrays:
            for i,form in enumerate(a['form']):
                if not (form in ['DEF 14A','DEFR14A'] or (form in ['8-K','8-K/A'] and '5.07' in a['items'][i])):continue
                if not '2021-09-01'<=a['filingDate'][i]<='2026-12-15':continue
                row={k:a[k][i] for k in ('form','filingDate','reportDate','accessionNumber','primaryDocument','items')}
                acc=row['accessionNumber'].replace('-','')
                row.update(symbol=s,cik=cik,issuer=info['name'],path=acc+'.htm',
                 url=f'https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/'+quote(row['primaryDocument']))
                entries[row['accessionNumber']]=row
        vals=sorted(entries.values(),key=lambda x:x['filingDate'])
        cand.extend(vals)
        proxies=[z for z in vals if z['form']=='DEF 14A']
        reports=[z for z in vals if z['form']=='8-K' and '2022-01-01'<=z['reportDate']<='2026-12-15']
        def day(t):return datetime.fromisoformat(t).date()
        count=0
        for x in reports:
            prox=[p for p in proxies if p['reportDate']==x['reportDate'] and p['filingDate']<x['reportDate']]
            typ='exact'
            if len(prox)!=1:
                prox=[p for p in proxies if 8<=(day(x['reportDate'])-day(p['filingDate'])).days<=115]
                typ='check-date'
            if len(prox)!=1: continue
            p=prox[0]
            selected.append(dict(id=s+'_'+x['reportDate'],symbol=s,cik=cik,issuer=info['name'],date=x['reportDate'],match=typ,
               proxy_date=p['filingDate'],proxy_acc=p['accessionNumber'],proxy_url=p['url'],proxy_path=p['path'],
               vote_date=x['filingDate'],vote_acc=x['accessionNumber'],vote_url=x['url'],vote_path=x['path']))
            count+=1
        summaries.append({'cik':cik,'symbol':s,'issuer':info['name'],'prox':len(proxies),'votes':len(reports),'matched':count})
        if ix%10==0:print(ix,s,info['name'],len(proxies),len(reports),count,flush=True)
        if ix%5==0:
            csvout('universe.csv',summaries);csvout('metadata.csv',cand);csvout('pairs.csv',selected)
    csvout('universe.csv',summaries);csvout('metadata.csv',cand);csvout('pairs.csv',selected)
    print('paired',len(selected),Counter(p['match'] for p in selected),errs,flush=True)
def files(mode,limit):
    rows=list(csv.DictReader((D/'data/pairs.csv').open(encoding='utf-8')))
    for i,row in enumerate(rows[:limit]):
        path=row[mode+'_path']
        if not (raw/path).exists() and (raw/row[mode+'_url'].split('/')[-1]).is_file() and row['symbol']=='AAPL' and row['date']=='2022-03-04':
            (raw/path).write_bytes((raw/row[mode+'_url'].split('/')[-1]).read_bytes())
        dat=download(row[mode+'_url'],path)
        if i%15==0:print(mode,i,row['id'],len(dat or b''),errs,flush=True)
    print(mode,'complete',len(rows[:limit]),errs,flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--phase',choices=['index','reports','proxies','all'],default='all')
    a.add_argument('--limit',type=int,default=None)
    o=a.parse_args()
    if o.phase in ['index','all']:index()
    if o.phase in ['reports','all']:files('vote',o.limit)
    if o.phase in ['proxies','all']:files('proxy',o.limit)
