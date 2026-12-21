"""Subsequent annual proxy text, independent of the vote readers."""
from filings import *
import pandas as pd
import numpy as np
from resample import draws,interval
from functools import lru_cache
OUT=D/'analysis'
BAND=[250,500,1000]
SOP=re.compile(r'\bsay.{0,5}?on.{0,5}?pay\b|\badvisory.{0,32}?(?:vote|approv\w*|resolution).{0,90}?(?:compensation|executive pay|remuneration)\b|\b(?:compensation|executive pay|remuneration).{0,65}?\badvisory.{0,28}?(?:vote|approv\w*|resolution)\b',re.I)
UNIT=r'\b(?:(?:share|stock)[ -]?holders?|investors?)\b'
ENGAGE=r'\b(?:engag\w*|outreach\w*)\b'
WORDS=re.compile(UNIT+'.{0,60}?'+ENGAGE+'|'+ENGAGE+'.{0,60}?'+UNIT,re.I)
@lru_cache(maxsize=8)
def readit(path):
    return gettxt(path)
def hits(text,year):
    row=[]
    for m in SOP.finditer(text):
        a,b=m.span()
        lo=max(a-1000,0);hi=min(b+1000,len(text))
        block=text[lo:hi]
        def marks(regex):
            return sorted([(max(0,a-lo-z.start(),lo+z.end()-b),lo+z.start(),lo+z.end()) for z in regex.finditer(block)])
        dates=marks(re.compile(r'\b'+str(year)+r'\b'));outreach=marks(WORDS)
        d=dates[0] if dates else (1001,None,None)
        e=outreach[0] if outreach else (1001,None,None)
        row.append(dict(start=a,end=b,date_start=d[1],date_end=d[2],contact_start=e[1],contact_end=e[2],radius=max(d[0],e[0])))
    return row
def prepare():
    recs=lines(DATA/'items.jsonl')
    dates={x['acc']:x['selected'] for x in records(DATA/'meetings.csv')}
    meeting=defaultdict(dict);ref={}
    for r in records(DATA/'pairs.csv'):
        meeting[r['symbol'],int(dates[r['vote_acc']][:4])][dates[r['vote_acc']]]=r
        ref[r['vote_acc']]=r
    frames={(x['symbol'],x['year']):x for x in recs if x['kind']=='PAY'}
    windows=[];df=[];excl=[]
    for (s,year),t in sorted(frames.items()):
        if year>2025:continue
        f=[p for p in meeting[s,year+1].values() if p['proxy_date']>t['date']]
        if len(f)!=1:
            excl.append(dict(task=t['task'],candidate_count=len(f)))
            continue
        future=frames.get((s,year+1))
        r=dict(task=t['task'],symbol=s,year=year,alert=t['alert'],d=t['dissent'],future_pay_task=future['task'] if future else '',future_alert=future['alert'] if future else None)
        for wave,z,yr in [('before',ref[t['vote_acc']],year-1),('after',f[0],year)]:
            text=readit(z['proxy_path']);ws=hits(text,yr)
            r[wave+'_proxy']=z['proxy_acc'];r[wave+'_url']=z['proxy_url'];r[wave+'_text_sha256']=sha(text.encode('utf-8'))
            r[wave+'_chars']=len(text);r[wave+'_mentions']=len(ws)
            r[wave+'_radius']=min([w['radius'] for w in ws]+[1001])
            for w in ws:windows.append(dict(task=t['task'],wave=wave,year=yr,**w))
        df.append(r)
    assert len(df)+len(excl)==324
    writecsv(DATA/'followup.csv',df);writecsv(DATA/'followup_windows.csv',windows);writecsv(DATA/'followup_excluded.csv',excl)
    print('prior',len(df),'excluded',len(excl),'windows',len(windows))
def analyze():
    z=pd.read_csv(DATA/'followup.csv');w=pd.read_csv(DATA/'followup_windows.csv')
    for wave in ['before','after']:
        t=w[w.wave==wave].groupby('task').radius.min()
        assert np.all(z[wave+'_radius']==z.task.map(t).fillna(1001))
    stats=[]
    for yr,x in [('overall',z)]+list(z.groupby('year')):
        for k in BAND:
            before=(x.before_radius<=k).astype(float);after=(x.after_radius<=k).astype(float)
            for outcome,flag in [('after',after),('before',before),('change',after-before),('future_alert',x.future_alert)]:
                if k!=500 and outcome=='future_alert':continue
                take=flag.notna();y=flag[take].to_numpy()
                f=x.loc[take,'alert'].to_numpy()
                weights=draws(x.loc[take,'symbol'])
                def value(a):
                    tot=weights@a;prop=(weights@(y*a))/np.where(tot>0,tot,np.nan)
                    return int(a.sum()),int(y@a),float((y@a)/max(1,a.sum())),prop
                n1,v1,p1,a=value(f);n0,v0,p0,b=value(1-f)
                low,high=interval(a-b)
                stats.append(dict(year=yr,radius=k,indicator=outcome,n1=n1,hits1=v1,p1=p1,n0=n0,hits0=v0,p0=p0,gap=p1-p0,lo=low,hi=high,firms=x.loc[take,'symbol'].nunique()))
    df=pd.DataFrame(stats)
    df.to_csv(OUT/'followup_summary.csv',index=False)
    print(df[(df.year=='overall') & ((df.radius==500)|(df.indicator=='after'))].round(4).to_string(index=False))
    sample=[]
    for (flag,hit),g in z.groupby(['alert',z.after_radius<=500]):
        keys=sorted(g.task,key=lambda s:sha(('followup|'+s).encode()))[:4]
        sample+=keys
    (OUT/'followup_audit.txt').write_text('\n'.join(sample)+'\n',encoding='utf-8')
    return z
if __name__=='__main__':
    if '--prepare' in sys.argv:prepare()
    analyze()
