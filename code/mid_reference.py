"""Reference curation for the final company frame. Does not call an evaluated reader."""
from filings import *
import reserve_reference as prior
from external_read import section
from check_facts import ReadRows,occurs,nums
from generate import evidence
M=D/'mid'
def propose():
    prior.Z=M;prior.passages();prior.propose()
    candidates=records(M/'proposed.csv');files=lines(M/'passages.jsonl')
    assert len(candidates)==len(files)==len(records(M/'pairs.csv'))
    queue=[]
    for i,r in enumerate(candidates):
        z=files[i]['source'];t=section(gettxt(z['vote_path']))
        flags=[];u=r['excerpt'];p=r['proxy'];dt=r['date']
        if not dt.startswith('2026'):flags.append('date')
        if not r['proposed_F']:
            flags.append('missing')
        else:
            a,b=int(r['proposed_F']),int(r['proposed_A'])
            alt=ReadRows((RAW/z['vote_path']).read_bytes().decode('utf8','replace'))
            close=any(occurs([a,b],nums(h)) is not None for h in alt.units)
            if not close:flags.append('narrative')
            if re.search(r'\d{1,3}(,\d{3}){1,4}\.\d*[1-9]',u[-121:]):flags.append('fraction')
            if not re.search(r'(?i)executive|compensation|advisory|say.on.pay|remuneration',u[-235:]):flags.append('scope')
            if not re.search(r'(?i)\b(for|favor)\b.{0,70}?\bagainst\b',u[-262:]):flags.append('labels')
            if min(a,b)<1000000 or a<b or int(r['score'])<8:flags.append('check')
            if re.search(r'(?i)golden parachute|non.employee|annual incentive|frequency|election of|approval of .*plan|directors.{0,13}remuneration|appointment of|ratif|SWISS',u[-206:-63]):flags.append('other')
        if not re.search(r'(?i)executive|compensation|say.on.pay|remuneration',p) or (r['proxy_method']=='sentence' and not re.search(r'(?i)\bfor\b.{0,77}(?:compensation|say.on.pay|executive pay|remuneration)',p)) or (r['proxy_method']=='heading' and not re.search(r'(?i)(?:compensation|say.on.pay|NEOs?|executive officers?|executive pay).{0,28}\bFOR\b',p)):
            flags.append('proxy')
        if re.search(r'(?i)\bfor\b.{0,60}(?:nominee|election|appointment|KPMG|ratif|standards?|committee|frequen|201\d|incentive plan|equity plan|vote required|Against\b)|\b(votes? cast|if voted).{0,10}\bfor\b',p):
            flags.append('checkproxy')
        queue.append(dict(i=i,key=r['key'],reg=z['symbol'],date=dt,report=z['meeting_v'],prx=z['meeting_p'],vote=repr((r['proposed_F'],r['proposed_A'])),why=' '.join(flags)))
    print('review',Counter(y for r in queue for y in r['why'].split()))
    writecsv(M/'queue.csv',queue)
def numeric(v,stamp):
    c=date.fromisoformat(stamp)
    return bool(dated(v,stamp) or stamp in v[:1500] or re.search(rf'\b0?{c.month}[/.-]0?{c.day}[/.-]{c.year}\b',v[:1500]))
def stage():
    corrections=json.loads((M/'corrections.json').read_bytes())
    rows=records(M/'proposed.csv');files=lines(M/'passages.jsonl')
    assert len(rows)==len(files)==len(records(M/'pairs.csv'))==len(set(x['key'] for x in rows))
    assert set(corrections).issubset({r['key'] for r in rows})
    data=[];inputs=[];checks=[];exc=[];snips={}
    for i,(r,w) in enumerate(zip(rows,files)):
        key=r['key'];change=corrections.get(key,{})
        if 'exclude' in change:
            exc.append(dict(key=key,reason=change['exclude']));continue
        src=w['source'];s=src['symbol']
        t=gettxt(src['vote_path']);b=section(t);p=gettxt(src['proxy_path'])
        stamp=change.get('date',r['date'])
        assert stamp.startswith('2026') and src['proxy_date']<stamp<=src['vote_date'] and numeric(t,stamp) and numeric(p,stamp),key
        x,y=map(int,change.get('proxy_span',[r['begin'],r['end']]))
        advice=p[x:y]
        assert re.search(r'(?i)\b(?:for|in favor)\b',advice) and re.search('(?i)compensation|executive|say.on.pay|remuneration',advice),key
        f,g=map(int,change.get('counts',[r['proposed_F'],r['proposed_A']]))
        def fmt(n):return next(j for j in [f'{n:,}',str(n),f'{n:,}'.replace(',','.')] if j in b)
        one,two=fmt(f),fmt(g)
        start=b.index(one)
        if g==0:
            zeros=re.search(r'(?<![\d,])0(?![\d,])',b[start+len(one):])
            assert zeros and zeros.start()<45,key
            end=start+len(one)+zeros.end()
        else:end=b.index(two,start+len(one))+len(two)
        if end-start>210:
            start=b.rindex(one,0,end)
        assert min(f,g)>=0 and f!=g and end-start<210,key
        reader=ReadRows((RAW/src['vote_path']).read_bytes().decode('utf8','replace'))
        def confirms(text):
            if min(f,g)>0:return occurs([f,g],nums(text)) is not None
            return re.search(r'(?<!\d)'+re.escape(one)+r'\s+0(?!\d)',text) is not None
        parsed=confirms(' '.join(reader.all))
        assert parsed,key
        same=any(confirms(s) for s in reader.units)
        uid=s+'-'+stamp+'-PAY'
        case=dict(task=uid,symbol=s,cik=src['cik'],meeting=uid[:-4],date=stamp,year=int(stamp[:4]),kind='PAY',number=None,
             target='Advisory vote on named executive officer compensation',rec='FOR',F=f,A=g,winner='FOR' if f>g else 'AGAINST',
             dissent=g/(f+g),alert=int(10*g>3*(f+g)),proxy_acc=src['proxy_acc'],vote_acc=src['vote_acc'],
             proxy_url=src['proxy_url'],vote_url=src['vote_url'],proxy_date=src['proxy_date'],vote_date=src['vote_date'],
             proxy_sha=sha((RAW/src['proxy_path']).read_bytes()),vote_sha=sha((RAW/src['vote_path']).read_bytes()),
             proxy_begin=x,proxy_end=y,vote_offset=t.index(b)+start,idx=None,header_class='midcap',
             split='mid',pilot=0,sibling='')
        data.append(case);snips[uid]=dict(full=b,proxy=advice,tally=b[max(0,start-295):end+69],note=change.get('note','matched advisory vote'))
        checks.append(dict(task=uid,key=key,tally_same_row=int(same),report_start=t.index(b),report_end=t.index(b)+len(b),note=snips[uid]['note']))
        inputs.append(dict(task=uid,condition='full',prompt=evidence(case,'full',b)))
    assert len(data)==len(snips)==len(set(k['cik'] for k in data))
    assert not {int(x['cik']) for x in data}&{int(x['cik']) for base in [DATA,D/'external',D/'reserve'] for x in lines(base/'items.jsonl')}
    save(M/'items.jsonl',data);writecsv(M/'items.csv',data);save(M/'inputs.jsonl',inputs)
    writecsv(M/'checks.csv',checks);writecsv(M/'excluded.csv',exc);jdump(M/'evidence.json',snips)
    print('proposals',len(data),'alerts',sum(x['alert'] for x in data),'opposed',sum(x['winner']=='AGAINST' for x in data))
    print('largest input',max(len(x['prompt']) for x in inputs),'same row',sum(x['tally_same_row'] for x in checks))
if __name__=='__main__':
    if '--finish' in sys.argv:stage()
    else:propose()
