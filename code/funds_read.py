"""Extract matching keys separately from fund actions. XML row ordinals start at one."""
from funds_collect import *
from lxml import etree
from filings import lines,DATA,save,norm
from collections import Counter

def stream(rec):
    path=CACHE/rec['path']
    with path.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==rec['sha256']
    series=rec['series']
    parser=etree.iterparse(str(path),events=('end',),tag='{*}proxyTable',resolve_entities=False,no_network=True)
    for j,(_,el) in enumerate(parser,start=1):
        if series in {k.text for k in el.iterfind('{*}voteSeries')}:
            yield rec['accession']+'#'+str(j),el
        el.clear()
        while el.getprevious() is not None:del el.getparent()[0]
def val(e,key):
    return norm(e.findtext('{*}'+key) or '')
def read():
    extra=D/'external'
    items=lines(DATA/'items.jsonl')+lines(extra/'items.jsonl')
    days={p['date'] for p in items if '2025-01-01'<=p['date']<='2026-06-30'}
    out=[]
    for r in records(DIR/'receipts.csv'):
        z=0
        for key,e in stream(r):
            dt=datetime.strptime(val(e,'meetingDate'),'%m/%d/%Y').date().isoformat()
            if dt not in days:continue
            issuer=val(e,'issuerName')
            cat='|'.join([v.text for v in e.iterfind('.//{*}categoryType') if v.text])
            out.append(dict(key=key,issuer=issuer,date=dt,category=cat,source=val(e,'voteSource'),description=val(e,'voteDescription'),fund=r['fund']))
            z+=1
        print(r['fund'],r['year'],z,flush=True)
    save(DIR/'matching_keys.jsonl',out)
    print(Counter(r['source'] for r in out));print(Counter(r['category'] for r in out).most_common(10))
if __name__=='__main__':read()
