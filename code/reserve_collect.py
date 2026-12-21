"""Two-year issuer-disjoint reserve. Use --frame to save the roster before retrieval."""
from filings import *
from collect import download
from datetime import date
from urllib.parse import quote
Z=D/'reserve';Z.mkdir(exist_ok=True)
def fresh():
    file=RAW/'constituents.csv'
    assert sha(file.read_bytes())=='dec7a7691f034865b70db563ef71850b546934c5ae9bf33055d20bf706b865f6'
    blocked={int(z['cik']) for z in records(DATA/'universe.csv')}
    allids={int(z['CIK']):z for z in records(file)}
    ids=sorted(set(allids)-blocked,key=lambda c:sha(f'external2026|{c:010d}'.encode()))
    assert len(ids)==400 and ids[:200]==[int(m['cik']) for m in records(D/'external/frame.csv')]
    frame=[dict(position=j+201,cik=str(c),symbol=allids[c]['Symbol'],issuer=allids[c]['Security'],industry=allids[c]['GICS Sector']) for j,c in enumerate(ids[200:])]
    writecsv(Z/'frame.csv',frame)
    print('reserve roster',len(frame),'local metadata files already present',sum((RAW/f'CIK{int(c):010d}.json').exists() for c in ids[200:]))
def main():
    locks=json.loads((D/'protocol/reserve_lock.json').read_bytes())
    for p,h in locks['files'].items(): assert sha((D/p).read_bytes())==h,p
    meta=[];pairs=[]
    for i,row in enumerate(records(Z/'frame.csv')):
        if i%20==0:print('roster',i,row['symbol'],flush=True)
        num=int(row['cik']);file=f'CIK{num:010d}.json'
        base='https://data.sec.gov/submissions/'
        data=download(base+file,file,True)
        if not data:continue
        v=json.loads(data)['filings'];parts=[v['recent']]
        for o in v['files']:
            if o['filingTo']>='2024-08-01':
                old=download(base+o['name'],o['name'],True)
                if old:parts.append(json.loads(old))
        ms={}
        for p in parts:
            for a,form in enumerate(p['form']):
                if form not in ('DEF 14A','DEFC14A','DEFR14A') and not(form in ('8-K','8-K/A') and '5.07' in p['items'][a]):continue
                if not '2024-08-01'<=p['filingDate'][a]<='2026-12-15':continue
                z=dict(row)
                z.update({k:p[k][a] for k in ('form','filingDate','reportDate','accessionNumber','primaryDocument','items')})
                acc=z['accessionNumber'].replace('-','')
                z.update(path=acc+'.htm',url=f'https://www.sec.gov/Archives/edgar/data/{num}/{acc}/'+quote(z['primaryDocument']))
                ms[acc]=z
        meta.extend(ms.values())
        for p in ms.values():
            if p['form'] not in ('DEF 14A','DEFC14A'):continue
            for a in ms.values():
                if a['form']!='8-K' or a['filingDate']<'2025-01-01':continue
                lag=(date.fromisoformat(a['filingDate'])-date.fromisoformat(p['filingDate'])).days
                if not 8<=lag<=130:continue
                pairs.append(dict(**row,proxy_date=p['filingDate'],meeting_p=p['reportDate'],proxy_acc=p['accessionNumber'],
                      proxy_url=p['url'],proxy_path=p['path'],vote_date=a['filingDate'],meeting_v=a['reportDate'],
                      vote_acc=a['accessionNumber'],vote_url=a['url'],vote_path=a['path']))
    writecsv(Z/'metadata.csv',meta);writecsv(Z/'pairs.csv',pairs)
    print('pairs',len(pairs),'issuers',len(set(p['symbol'] for p in pairs)),flush=True)
    for z in meta:
        if z['form'] in ('8-K/A','DEFR14A') and z['filingDate']>='2025-01-01':download(z['url'],z['path'])
    for role in ['vote','proxy']:
        for j,z in enumerate(pairs):
            if j%25==0:print(role,j,z['symbol'],flush=True)
            download(z[role+'_url'],z[role+'_path'])
    print('done',flush=True)
if __name__=='__main__':
    if '--frame' in sys.argv:fresh()
    else:main()
