"""Match proxy votes using issuer names, dates, proposal order and text. No access to vote direction."""
from funds_read import *
from collections import defaultdict
from difflib import SequenceMatcher
import unicodedata
from functools import lru_cache
def canon(x):
    t=unicodedata.normalize('NFKD',x.casefold()).encode('ascii','ignore').decode().replace('&',' and ')
    return ' '.join(re.findall('[a-z0-9]+',t))
@lru_cache(maxsize=4096)
def company(x):
    s=' '+canon(x)+' '
    s=re.sub(r'\b(?:the|incorporated|inc|company|cos|corp|corporation|companies|co|ltd|limited|plc|shares|class [ab]|com|common stock|new|sa|nv|group|and|na|holdings?|de|delaware)\b',' ',s)
    return s.replace(' ','')
ALIAS={'AMT':['americantower'],'GE':['geaerospace'],'SCHW':['charlesschwab'],'WFC':['wellsfargo'],
       'JCI':['johnsoncontrolsinternational'],'GEHC':['gehealthcaretechnologies'],'LYB':['lyondellbasellindustriesnv'],
       'WTW':['willistowerswatsonpublic'],'APD':['airproductschemicals'],'FIS':['fidelitynatlinformationservices'],
       'SMCI':['supermicrocomputer'],'DPZ':['dominospizza'],'RCL':['royalcaribbeancruises'],
       'MTD':['mettlertoledointernational'],'DD':['dupontnemours'],'SLB':['slb','slbnv'],
       'CTSH':['cognizanttechnologysolutions'],'NXPI':['nxpsemiconductorsnv'],'VMRK':['equityresidential']}
def source():
    firms={x['symbol']:x['issuer'] for x in records(DATA/'universe.csv')+records(D/'external/frame.csv')}
    tasks=lines(DATA/'items.jsonl')+lines(D/'external/items.jsonl')
    meetings=defaultdict(list)
    for t in tasks:
        if '2025-01-01'<=t['date']<='2026-06-30':
            meetings[t['symbol'],t['date']].append({k:t[k] for k in ['task','number','kind','idx','symbol','date']})
    assert sum(map(len,meetings.values()))==531
    keys=defaultdict(lambda:defaultdict(list))
    for z in lines(DIR/'matching_keys.jsonl'):
        keys[z['fund'],z['date']][company(z['issuer'])].append(z)
    return firms,meetings,keys
def identify(names,firms,s):
    a=company(firms[s]);ans={v for v in names if v in [a,*ALIAS.get(s,[])]}
    return ans
def check_names():
    firms,meetings,keys=source()
    bad=defaultdict(set);count=0
    for s,t in meetings:
        a=company(firms[s])
        for fund in SERIES:
            match=identify(keys[fund,t],firms,s)
            if not match:
                count+=1
                ranked=sorted(keys[fund,t],key=lambda b:-SequenceMatcher(None,a,b).ratio())
                if ranked:bad[s,a].add((ranked[0],round(SequenceMatcher(None,a,ranked[0]).ratio(),2)))
                else:bad[s,a].add(('',0))
    print(len(meetings),'missing',count,'types',len(bad))
    for pair,x in bad.items():print(pair,*sorted(x, key=lambda t:-t[1])[:2])
FIRST={('C',2025):5,('DE',2025):4,('DUK',2025):4,('GOOG',2025):3,('GOOG',2026):5,
       ('HD',2025):4,('HD',2026):6,('NEE',2026):4,('PEP',2026):4,('SBUX',2026):4,('TSLA',2025):7}
@lru_cache(maxsize=6400)
def keydesc(t):
    x=re.sub(r'\bal\b','ai',canon(t))
    x=re.sub(r'\bdel goals','dei goals',x)
    x=re.sub(r'\b(request|regard)ing\b',r'\1',x)
    return x.replace('board to issue','board issue').replace('titled request a shareholder','titled shareholder')
def pay(z):
    desc=z['description']
    return bool(z['source']=='ISSUER' and not re.search(r'(?i)frequenc|how often|future.*votes|interval|severance|termination|golden parachute|swiss|auditor|deloitte|should be held every',desc) and
                (('SAY-ON-PAY' in z['category']) or (re.search('(?i)advisory|say.on.pay',desc) and re.search('(?i)compensation|executive pay|remuneration',desc))))
def linking():
    firms,ms,K=source()
    v=json.loads((DATA/'evidence.json').read_bytes())
    result=[];seen=set();ambig=[];review=[]
    for (s,t),items in ms.items():
        allrows={}
        for fund in SERIES:
            lookup=K[fund,t]
            allrows[fund]=[k for alias in sorted(identify(lookup,firms,s)) for k in lookup[alias]]
        shr=[it for it in items if it['kind']=='SH']
        browse=[r for r in allrows['Fidelity'] if r['source']=='SECURITY HOLDER']
        first=FIRST.get((s,int(t[:4])))
        if shr and first is None:
            assert len(shr)==len(browse),(s,t)
        for z in items:
            uid=z['task'];kind=z['kind']
            if kind=='SH':
                j=z['number']-first if first is not None else sorted([x['number'] for x in shr]).index(z['number'])
                des=browse[j]['description'];target=keydesc(des)
                duplicate=sum(keydesc(x['description'])==target for x in browse)>1
                review.append(dict(task=uid,issuer=s,ordinal=j+1,count=len(browse),return_caption=v[uid]['agenda'],proposal=des))
            for fund,rows in allrows.items():
                if kind=='SH' and duplicate:
                    result.append(dict(task=uid,fund=fund,status='ambiguous description',nraw=0,ids=''))
                    continue
                if kind=='SH':
                    select=[k for k in rows if keydesc(k['description'])==target]
                else:select=[k for k in rows if pay(k)]
                desc={keydesc(k['description']) for k in select}
                status='matched'
                if not rows:status='no issuer-date'
                elif not select:status='no item'
                elif len(desc)>1 and kind=='PAY' and s not in ['GE','GRMN','AON','AFL']:status='multiple wordings'
                if status in ['no item','multiple wordings']:
                    picks=[k['description'] for k in rows if k['source']=='SECURITY HOLDER'] if kind=='SH' else [k['description'] for k in rows if 'PAY' in k['category'] or re.search(r'(?i)pay|compensation',k['description'])]
                    ambig.append(dict(task=uid,fund=fund,status=status,expected=des if kind=='SH' else 'pay',candidates=' ## '.join(dict.fromkeys(picks))))
                ids=[k['key'] for k in select]
                assert not seen.intersection(ids)
                seen.update(ids)
                result.append(dict(task=uid,fund=fund,status=status,nraw=len(ids),ids='|'.join(ids)))
    writecsv(DIR/'review.csv',review);writecsv(DIR/'ambiguous.csv',ambig)
    writecsv(DIR/'matched.csv',result)
    print('status',Counter((q['fund'],q['status']) for q in result))
    for r in ambig[:12]:print(r['task'],r['fund'],r['candidates'][:207])
if __name__=='__main__':linking()
