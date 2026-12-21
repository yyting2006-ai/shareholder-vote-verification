"""Final issuer test, public mid-cap roster. Reuse the same pay eligibility rules."""
from filings import *
from collect import download,session
from urllib.parse import quote
from datetime import date
M=D/'mid';M.mkdir(exist_ok=True)
def frame():
    raw=(RAW/'midcap_table.html').read_bytes()
    assert sha(raw)=='4517509a3e30027052b826e42c096223eb425bfc2fd837c42fc839d9962cebaf'
    sym=(RAW/'company_tickers.json').read_bytes()
    assert sha(sym)=='000b48825b73e07a3b7474e21a81f9b475ff6f707c36bcd9100192f8d4f1947c'
    tick={k['ticker']:int(k['cik_str'])for k in json.loads(sym).values()}
    h=html.fromstring(raw.decode('utf8'))
    prev=[x for b in [DATA/'universe.csv',D/'external/frame.csv',D/'reserve/frame.csv'] for x in records(b)]
    ids={int(x['cik']) for x in prev};tickers={x['symbol'].replace('.','-') for x in prev}
    out=[]
    for i,row in enumerate(h.xpath('//table[@id="constituents"]//tr')[1:]):
        sym,firm,industry=[norm(k.text_content()) for k in row.xpath('./td')[:3]]
        clean=sym.replace('.','-');reg=tick[clean]
        if clean in tickers or int(reg) in ids:continue
        out.append(dict(position=i+1,cik=reg,symbol=sym,issuer=firm,industry=industry))
    assert len(out)==len({r['cik'] for r in out})==400
    writecsv(M/'frame.csv',out);print(len(out),'companies, existing data',sum((RAW/f"CIK{x['cik']:010d}.json").exists() for x in out))
def link(issuer):
    cid=int(issuer['cik'])
    base='https://data.sec.gov/submissions/'
    fn=f'CIK{cid:010d}.json';packet=download(base+fn,fn,True)
    if not packet:return [],[]
    record=json.loads(packet);assert int(record['cik'])==cid
    fs=record['filings'];parts=[fs['recent']]
    for file in fs['files']:
        if file['filingTo']>='2025-08-01':
            value=download(base+file['name'],file['name'],True)
            if value:parts.append(json.loads(value))
    obs={}
    for block in parts:
        for i,form in enumerate(block['form']):
            if not '2025-08-01'<=block['filingDate'][i]<='2026-12-15':continue
            if not (form in ('DEF 14A','DEFC14A','DEFR14A') or (form in ('8-K','8-K/A') and '5.07' in block['items'][i])):continue
            v={k:block[k][i] for k in ('form','filingDate','reportDate','accessionNumber','primaryDocument','items')}
            acc=v['accessionNumber'].replace('-','')
            obs[acc]=dict(**issuer,**v,path=acc+'.htm',url=f'https://www.sec.gov/Archives/edgar/data/{cid}/{acc}/'+quote(v['primaryDocument']))
    links=[]
    for proxy in [e for e in obs.values() if e['form'] in ('DEF 14A','DEFC14A')]:
        for vote in [e for e in obs.values() if e['form']=='8-K' and e['filingDate']>='2026-01-01']:
            gap=(date.fromisoformat(vote['filingDate'])-date.fromisoformat(proxy['filingDate'])).days
            if not 8<=gap<=130:continue
            links.append(dict(**issuer,proxy_date=proxy['filingDate'],meeting_p=proxy['reportDate'],proxy_acc=proxy['accessionNumber'],
                       proxy_url=proxy['url'],proxy_path=proxy['path'],vote_date=vote['filingDate'],meeting_v=vote['reportDate'],
                       vote_acc=vote['accessionNumber'],vote_url=vote['url'],vote_path=vote['path']))
    return list(obs.values()),links
def collect():
    lock=json.loads((D/'protocol/mid_lock.json').read_bytes())
    for p,h in lock['files'].items():assert sha((D/p).read_bytes())==h,p
    meta=[];pairs=[]
    for j,x in enumerate(records(M/'frame.csv')):
        if j%30==0:print('issuer',j,x['symbol'],flush=True)
        a,b=link(x);meta+=a;pairs+=b
    writecsv(M/'metadata.csv',meta);writecsv(M/'pairs.csv',pairs)
    print('document pairs',len(pairs),'at',len({x['symbol'] for x in pairs}),'firms',flush=True)
    for r in meta:
        if r['form'] in ('DEFR14A','8-K/A') and r['filingDate']>='2026-01-01':
            download(r['url'],r['path'])
    for role in ['vote','proxy']:
        for j,z in enumerate(pairs):
            if j%25==0:print(role,j,z['symbol'],flush=True)
            download(z[role+'_url'],z[role+'_path'])
    print('done',flush=True)
if __name__=='__main__':
    if '--frame' in sys.argv:frame()
    else:
        if '--direct' in sys.argv:session.trust_env=False
        collect()
