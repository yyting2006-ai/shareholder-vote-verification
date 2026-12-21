"""Obtain only the relevant public vote tables for three pre-specified index funds."""
from collect import download,session,ua,raw
from filings import D,records,writecsv,sha,jdump
import json,re,os,time,sys,hashlib
from datetime import datetime,timezone
from lxml import html
DIR=D/'funds';DIR.mkdir(exist_ok=True)
CACHE=raw/'funds';CACHE.mkdir(exist_ok=True)
SERIES={'Vanguard':('36405','S000002839'),'Fidelity':('819118','S000006027'),'iShares':('1100663','S000004310')}
def index():
    docs=[]
    for name,(issuer,series) in SERIES.items():
        target='CIK'+issuer.zfill(10)+'.json'
        rawdoc=json.loads(download('https://data.sec.gov/submissions/'+target,target,True))
        parts=[rawdoc['filings']['recent']]
        for item in rawdoc['filings']['files']:
            if item['filingTo']>='2025-07-01':
                parts.append(json.loads(download('https://data.sec.gov/submissions/'+item['name'],item['name'],True)))
        for part in parts:
            for i,form in enumerate(part['form']):
                day=part['filingDate'][i]
                if form not in ('N-PX','N-PX/A') or not '2025-07-01'<=day<='2026-12-15':continue
                acc=part['accessionNumber'][i];year=part['reportDate'][i][:4]
                url=f'https://www.sec.gov/Archives/edgar/data/{issuer}/{acc.replace("-","")}/'
                page=download(url+acc+'-index.htm','funds/'+acc+'.htm')
                if not page:continue
                doc=html.fromstring(page)
                validated=series in doc.text_content()
                print(name,year,form,acc,'series',validated,flush=True)
                for row in doc.xpath('//table//tr'):
                    t=[' '.join(v.text_content().split()) for v in row.xpath('.//td')]
                    if len(t)<5 or not t[2].lower().endswith('.xml') or t[2]=='primary_doc.xml':continue
                    docs.append(dict(fund=name,cik=issuer,series=series,matched=int(validated),year=year,form=form,accession=acc,filed=day,
                              name=t[2],size=t[4],url=url+t[2],path=acc+'_'+t[2]))
    writecsv(DIR/'documents.csv',docs)
    print('XML records',len(docs))
    for doc in docs[:12]: print(doc['fund'],doc['year'],doc['name'],doc['size'])
def fetch():
    if not ua:raise SystemExit('Set SEC_USER_AGENT first.')
    items=records(DIR/'documents.csv')
    for meta in items:
        if meta['matched']!='1':continue
        path=CACHE/meta['path']
        if path.exists():continue
        time.sleep(1.2)
        print('start',meta['url'],flush=True)
        with session.get(meta['url'],stream=True,timeout=(12,120)) as r:
            if r.status_code in (403,429):raise SystemExit('Access restriction. Stop until access restored.')
            if not r.ok: print('unavailable',r.status_code);continue
            t=path.with_suffix('.xml.part')
            with t.open('wb') as sink:
                for chunk in r.iter_content(1024*1024):
                    sink.write(chunk)
            with t.open('rb') as o:first=o.read(1024)
            if b'proxyTable' not in first and b'proxyVote' not in first and b'voteTable' not in first: print('check response',first[:120]);continue
            t.replace(path)
            print('received',path.stat().st_size,flush=True)
    manifest=[]
    for m in items:
        path=CACHE/m['path']
        if not path.is_file(): continue
        with path.open('rb') as o:digest=hashlib.file_digest(o,'sha256').hexdigest()
        manifest.append(dict(**m,bytes=path.stat().st_size,sha256=digest))
    writecsv(DIR/'receipts.csv',manifest)
if __name__=='__main__':
    if '--fetch' in sys.argv:fetch()
    else:index()
