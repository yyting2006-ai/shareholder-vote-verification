"""Check filings designated as amendments. Uses the same SEC fair access settings."""
from filings import *
from collect import download
data=[]
for z in records(DATA/'metadata.csv'):
    if z['form'] not in ('8-K/A','DEFR14A'): continue
    b=download(z['url'],z['path'])
    if not b:continue
    t=gettxt(z['path'])
    k=re.search(r'(?i)(?:explanatory note|amendment no|additional information|supplement to|5\.07.{0,16}submission)',t)
    start=k.start() if k else 1250
    data.append(dict(id=z['symbol']+'_'+z['filingDate'],date=z['reportDate'],acc=z['accessionNumber'],form=z['form'],url=z['url'],path=z['path'],hash=sha(b),evidence=t[start:start+780],rows=len(groupnum(t))))
writecsv(DATA/'amendments.csv',data)
print('Amendments',len(data))
