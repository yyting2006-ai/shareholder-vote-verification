"""Advisory pay reference collection on the reserve. No role discrimination policy or model imports."""
import external_read as er
from external_verify import find_recommendation,ReadRows,nums,occurs
from filings import *
from generate import evidence
Z=D/'reserve'
def passages():
    er.X=Z;er.collect()
def propose():
    source=lines(Z/'passages.jsonl');recent=records(Z/'passages.csv')
    follow=[];choices=[]
    assert len(source)==len(recent)
    for i,(z,t) in enumerate(zip(source,recent)):
        r=z['source'];v=er.section(gettxt(r['vote_path']))
        if not (RAW/r['proxy_path']).exists():continue
        p=gettxt(r['proxy_path'])
        arr=find_recommendation(p);pick=z['results']
        if arr:score,l,h,how=arr[0];msg=p[l:h]
        else:score,l,h,how,msg=0,0,0,'',''
        if pick:
            top=pick[0];n=top['start']
            prefix=v[max(0,n-320):n]
            after=v[n:n+85]
            joined=prefix+after
        else:prefix=after=joined='';n=0
        warnings=[]
        if not t['date'] or t['date'][:4] not in ['2025','2026']:warnings.append('date')
        if not pick:warnings.append('vote_absent')
        if len(pick)>1 or (pick and top['score']<9):warnings.append('vote_weak')
        if not re.search(r'(?i)advisory|say.{0,4}on.{0,4}pay|non.{0,3}binding',prefix[-235:]):warnings.append('advisory')
        if not re.search(r'(?i)\b(?:for|favor)\b.{0,70}?\bagainst\b',joined[-249:]):warnings.append('columns')
        if re.search(r'(?i)frequen|audit|appoint|year.{0,15}year|nominee|director|plan|election|broker non-votes.{0,8}\d{1,3},\d{3}|ratif|\.00[^0-9]',joined[-207:]):warnings.append('check_vote')
        if not arr or score<12 or not re.search(r'(?i)compensation|say.{0,4}on.{0,4}pay',msg) or re.search(r'(?i)against|audit|retire|nominee|golden|shareholder proposal|frequen|option plan|appointment|incentive|ratif|election',msg):warnings.append('proxy')
        uid=r['symbol']+'-'+r['vote_date']+'-'+r['proxy_acc'][-6:]
        follow.append(dict(key=uid,symbol=r['symbol'],date=t['date'],meeting=r['meeting_v'],row=i,
             tally_start=n,proposed_F=t['F'],proposed_A=t['A'],score=t['vscore'],candidates=len(pick),
             proxy_method=how,proxy_score=score,begin=l,end=h,flags=' '.join(warnings),
             excerpt=joined,proxy=msg))
        choices.append(dict(key=uid,options=[(a,b,c,p[b:c]) for a,b,c,j in arr[:4]],alternative=z['proxy'][:2]))
    writecsv(Z/'proposed.csv',follow);save(Z/'options.jsonl',choices)
    print('files',len(follow),'unique keys',len({q['key'] for q in follow}),'flags',Counter(y for x in follow for y in x['flags'].split()))
    print('years',Counter(x['date'][:4] for x in follow))
def finalize():
    spec=json.loads((Z/'corrections.json').read_bytes())
    src=lines(Z/'passages.jsonl');chosen=records(Z/'proposed.csv')
    cases=[];snippets={};excl=[];checks=[]
    assert len(chosen)==len(src)==len(records(Z/'pairs.csv'))
    assert len(set(x['key'] for x in chosen))==len(chosen)
    assert set(spec).issubset({z['key'] for z in chosen})
    for u in chosen:
        k=u['key'];flags=spec.get(k,{})
        if flags.get('exclude'):
            excl.append(dict(key=k,reason=flags['exclude']));continue
        a=src[int(u['row'])];r=a['source']
        assert r['symbol']==u['symbol']
        dt=flags.get('date') or u['date']
        v,p=gettxt(r['vote_path']),gettxt(r['proxy_path']);body=er.section(v)
        cal=date.fromisoformat(dt)
        numdate=f'{cal.month}/{cal.day}/{cal.year}'
        assert dt and dt[:4] in ['2025','2026'] and r['proxy_date']<dt<=r['vote_date'] and dated(p,dt) and (dated(v,dt) or (numdate in v[:1200] and r['meeting_v']==dt)),k
        f,g=map(int,flags.get('counts',[u['proposed_F'],u['proposed_A']]))
        l,h=map(int,flags.get('proxy_span',[u['begin'],u['end']]))
        advice=p[l:h]
        assert re.search(r'(?i)\b(?:FOR|in favor)\b',advice) and re.search(r'(?i)executive|compensation|say.{0,4}on.{0,4}pay',advice),k
        def fmt(x):return next(q for q in [f'{x:,}',str(x),f'{x:,}'.replace(',','.')] if q in body)
        one,two=fmt(f),fmt(g);start=body.index(one);end=body.index(two,start+len(one))+len(two)
        assert min(f,g)>0 and f!=g and end-start<210,k
        tally=body[max(0,start-295):end+69]
        alt=ReadRows((RAW/r['vote_path']).read_bytes().decode('utf-8','replace'))
        assert occurs([f,g],nums(' '.join(alt.all))) is not None,k
        inline=any(occurs([f,g],nums(line)) is not None for line in alt.units)
        uid=u['symbol']+'-'+dt+'-PAY'
        case=dict(task=uid,symbol=u['symbol'],cik=r['cik'],meeting=uid[:-4],date=dt,year=int(dt[:4]),kind='PAY',number=None,
                 target='Advisory vote on named executive officer compensation',rec='FOR',F=f,A=g,winner='FOR' if f>g else 'AGAINST',
                 dissent=g/(f+g),alert=int(10*g>3*(f+g)),proxy_acc=r['proxy_acc'],vote_acc=r['vote_acc'],
                 proxy_url=r['proxy_url'],vote_url=r['vote_url'],proxy_date=r['proxy_date'],vote_date=r['vote_date'],
                 proxy_sha=sha((RAW/r['proxy_path']).read_bytes()),vote_sha=sha((RAW/r['vote_path']).read_bytes()),
                 proxy_begin=l,proxy_end=h,vote_offset=v.index(body)+start,idx=None,header_class='reserve',
                 split='reserve',pilot=0,sibling='')
        cases.append(case)
        snippets[uid]=dict(full=body,proxy=advice,tally=tally,note=flags.get('note','matched advisory vote'))
        checks.append(dict(task=uid,key=k,flags=u['flags'],tally_same_row=int(inline),report_start=v.index(body),report_end=v.index(body)+len(body),note=snippets[uid]['note']))
    assert len(cases)==len(snippets)
    assert not set(x['symbol'] for x in cases)&set(x['symbol'] for y in [DATA,D/'external'] for x in lines(y/'items.jsonl'))
    prompts=[dict(task=x['task'],condition='full',prompt=evidence(x,'full',snippets[x['task']]['full'])) for x in cases]
    excluded_symbols=set(x['symbol'] for x in records(Z/'frame.csv'))-set(x['symbol'] for x in cases)
    writecsv(Z/'items.csv',cases);save(Z/'items.jsonl',cases);save(Z/'inputs.jsonl',prompts)
    jdump(Z/'evidence.json',snippets);writecsv(Z/'excluded.csv',excl);writecsv(Z/'checks.csv',checks)
    print('cases',len(cases),'issuers',len(set(z['symbol'] for z in cases)), 'alerts',sum(z['alert'] for z in cases),'excluded',len(excl),'no record',sorted(excluded_symbols))
    print('row',Counter(q['tally_same_row'] for q in checks),'max prompt length',max(len(x['prompt']) for x in prompts))
if __name__=='__main__':
    if '--finish' in sys.argv:finalize()
    else:
        if '--recheck' not in sys.argv:passages()
        propose()
