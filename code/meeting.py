"""Recover joint meeting date from vote text and premeeting date, not the form header alone."""
from filings import *
from datetime import datetime,timedelta
MONTH=r'(?:January|February|March|April|May|June|July|August|September|October|November|December)'
CAL=re.compile(r'\b('+MONTH+r')\s*([0123]?\d)(?:st|rd|nd|th)?\s*,?\s*(202[123456])\b',re.I)
def occurrences(t):
    for m in CAL.finditer(t):
        try:d=datetime.strptime(' '.join(m.groups()),'%B %d %Y').date()
        except ValueError: continue
        yield d,m.start()
def report(t):
    hits=list(re.finditer(r'5\.07.{0,12}submission',t,re.I))
    start=hits[0].start()
    if len(hits)>1 and len(groupnum(t[start:hits[1].start()]))<2:start=hits[1].start()
    b=re.search(r'(?i)\b(?:item\s+(?:[689]\.\d\d|5\.0[238])\b|signatures?\s+(?:pursuant|in accordance)|section 9\. financial)',t[start+800:])
    end=(start+800+b.start()) if b else len(t)
    return t[start:end].strip()
def infer(z):
    v=gettxt(z['vote_path']);p=gettxt(z['proxy_path'])
    r=report(v);d0=date.fromisoformat(z['date'])
    candidates=sorted(set(d for d,i in occurrences(v) if abs((d-d0).days)<=10))
    early={k:[i for d,i in occurrences(r[:1000]) if d==k] for k in candidates}
    px=Counter();pxearly=Counter()
    for k,i in occurrences(p):
        if k in candidates:px[k]+=1;pxearly[k]+=int(i<36000)
    options=[d for d in candidates if px[d]]
    options.sort(key=lambda d: (len(early[d])>0,pxearly[d],px[d],d==d0),reverse=True)
    sel=options[0] if options else None
    return dict(id=z['id'],acc=z['vote_acc'],selected=sel.isoformat() if sel else '',both=len(options),rpos=str(early.get(sel,[])),freq=px[sel],early=pxearly[sel],options=' '.join(f'{d}({len(early[d])},{pxearly[d]},{px[d]})' for d in options))
if __name__=='__main__':
    arr=[]
    for x in records(DATA/'pairs.csv'):
        if (TEXT/(Path(x['proxy_path']).stem+'.txt')).exists():arr.append(infer(x))
    writecsv(DATA/'meetings.csv',arr)
    print(len(arr),'unmatched',sum(not a['selected'] for a in arr))
    print('changed',[(a['id'],a['selected']) for a in arr if not a['id'].endswith(a['selected']) or not a['selected']])
    print('multiple',[(a['id'],a['options']) for a in arr if a['both']>1 and (a['rpos']=='[]' or int(a['early'])<2)])
