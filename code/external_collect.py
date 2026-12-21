"""Issuer-disjoint, pay-only robustness set assembled without filtering by voting format."""
from collect import download
from filings import *
from datetime import date
X=D/'external';X.mkdir(exist_ok=True)
def choose():
    if (X/'frame.csv').exists():return records(X/'frame.csv')
    src=RAW/'constituents.csv'
    assert sha(src.read_bytes())=='dec7a7691f034865b70db563ef71850b546934c5ae9bf33055d20bf706b865f6'
    blocked={int(z['cik']) for z in records(DATA/'universe.csv')}
    allids={int(z['CIK']):z for z in records(src)}
    ids=sorted(set(allids)-blocked,key=lambda c:sha(f'external2026|{c:010d}'.encode()))
    assert len(ids)==400
    chosen=[dict(position=j+1,cik=str(c),symbol=allids[c]['Symbol'],issuer=allids[c]['Security'],industry=allids[c]['GICS Sector']) for j,c in enumerate(ids[:200])]
    writecsv(X/'frame.csv',chosen);return chosen
def main():
    ids=choose();allrows=[];pairs=[];unmatched=[]
    for row in ids:
        cik=int(row['cik']);name=f'CIK{cik:010d}.json'
        if int(row['position'])%20==1:print('metadata',row['position'],row['symbol'],flush=True)
        start='https://data.sec.gov/submissions/'
        js=download(start+name,name,True)
        if not js:unmatched.append(dict(**row,problem='metadata'));continue
        fs=json.loads(js)['filings'];parts=[fs['recent']]
        for f in fs['files']:
            if f['filingTo']>='2025-09-01':
                old=download(start+f['name'],f['name'],True)
                if old:parts.append(json.loads(old))
        relevant=[]
        for a in parts:
            for i,form in enumerate(a['form']):
                if not (form in ('DEF 14A','DEFC14A','DEFR14A') or (form in ['8-K','8-K/A'] and '5.07' in a['items'][i])):continue
                if not '2025-09-01'<=a['filingDate'][i]<='2026-12-15':continue
                r={k:a[k][i] for k in ('form','filingDate','reportDate','accessionNumber','primaryDocument','items')}
                acc=r['accessionNumber'].replace('-','')
                r.update(row)
                r.update(path=acc+'.htm',url=f'https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/'+r['primaryDocument'])
                relevant.append(r)
        allrows.extend(relevant)
        matched=0
        for p in [i for i in relevant if i['form'] in ('DEF 14A','DEFC14A')]:
            for v in [z for z in relevant if z['form']=='8-K' and z['filingDate']>='2026-01-01']:
                if v['reportDate'][:4]=='2025' and p['reportDate'][:4]=='2025':continue
                days=(date.fromisoformat(v['filingDate'])-date.fromisoformat(p['filingDate'])).days
                if not 8<=days<=130:continue
                pairs.append(dict(**row,proxy_date=p['filingDate'],meeting_p=p['reportDate'],proxy_acc=p['accessionNumber'],
                     proxy_url=p['url'],proxy_path=p['path'],vote_date=v['filingDate'],meeting_v=v['reportDate'],
                     vote_acc=v['accessionNumber'],vote_url=v['url'],vote_path=v['path']))
                matched+=1
        if not matched:unmatched.append(dict(**row,problem='no paired documents in window'))
    writecsv(X/'metadata.csv',allrows);writecsv(X/'pairs.csv',pairs);writecsv(X/'unmatched.csv',unmatched)
    print('candidate pairs',len(pairs),'unmatched',len(unmatched),flush=True)
    for r in allrows:
        if r['form'] in ('DEFR14A','8-K/A') and r['filingDate']>='2026-01-01':
            download(r['url'],r['path'])
    for role in ['vote','proxy']:
        for i,z in enumerate(pairs):
            if i%20==0:print(role,i,z['symbol'],flush=True)
            download(z[role+'_url'],z[role+'_path'])
if __name__=='__main__':main()
