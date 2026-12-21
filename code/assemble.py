"""Assemble fixed roster and attested numerical outcomes; create model inputs without gold labels."""
from scope import *
from meeting import report
from generate import evidence,digest
import datetime
from collections import Counter
def clean_record(p):
    x=p['evidence']
    if p['match']!='table':return 'no indexed recommendation row'
    if p['kind']=='SH':
        if re.search(r'\bFOR\b|(?i:counts? against|vote against none|against none|no recommendation|no voting recommendation)',x):return 'mixed or procedural direction'
        if not re.search(r'\b(?:AGAINST|Against)\b',x):return 'no clear opposition'
    else:
        if re.search(r'(?i)summary compensation table|pay[s]? for performance|target compensation for other|compensation actually paid|report card|compensation for (?:all )?other (?:neo|named)|pay ratio',x):return 'non-recommendation language'
        if not re.search(r'(?i)advisory|say.{0,4}on.{0,4}pay|approval|approve|vote.{0,6}for|proposal\s*\d.{0,52}executive compensation',x):return 'non-recommendation language'
    return ''
def win(f,a):return 'FOR' if f>a else 'AGAINST' if a>f else 'TIE'
def dissent(f,a,rec):return (a if rec=='FOR' else f)/(f+a)
def construct():
    cand=subset()
    ix={a['acc']:a for a in records(DATA/'meetings.csv')}
    px={(v['vote_acc'],int(v['idx'])):v for v in records(DATA/'proxy_matches.csv')}
    phash={x['acc']:x for x in records(DATA/'proxy_index.csv')}
    rhash={x['acc']:x for x in records(DATA/'report_index.csv')}
    tasks=[];data={};history=[];miss=[];seen=set()
    for z in records(DATA/'pairs.csv'):
        k=key(z)
        if z['id'] in seen:
            prev=next(y for y in records(DATA/'pairs.csv') if y['id']==z['id'])
            assert rhash[k]['text_sha']==rhash[prev['vote_acc']]['text_sha']
            continue
        seen.add(z['id'])
        t=gettxt(z['vote_path']);p=gettxt(z['proxy_path']);full=report(t)
        when=ix[k]['selected'];assert when and z['proxy_date']<when<=z['vote_date']
        assert dated(p,when) and dated(t,when)
        before=len(tasks)
        for a in cand.get(k,[]):
            n=a['number'];kind=a['kind']
            match=px[(k,a['idx'])]
            assert match['kind']==kind and match['number']==str(n or '')
            reason=clean_record(match)
            tid=z['symbol']+'-'+when+'-'+(kind if kind=='PAY' else f'SH{n:02}')
            if reason:
                miss.append({'task':tid,'acc':k,'index':a['idx'],'why':reason});continue
            rec='FOR' if kind=='PAY' else 'AGAINST'
            target='Advisory vote on named executive officer compensation' if kind=='PAY' else f'Shareholder proposal No. {n}'
            f,b=a['values'][:2]
            assert min(f,b)>0 and f!=b and max(f,b)>100000
            assert a['raw'] in full and p[int(match['begin']):int(match['end'])]==match['evidence']
            # End at the last count, including a following label in vertical disclosures.
            extra=re.match(r'(?i)(?:\.00)?(?:\s+(?:votes? |shares? )?(?:against|abstained|abstain|abstentions?|broker non[- ]votes?))?',t[a['end']:])[0]
            row=a['label']+' '+a['raw']+extra
            # Some firms print a common column legend far above all the agenda rows.
            # This rendering keeps values and tag but replaces the shared column layout.
            focus=a['label']+f' | Votes FOR: {f:,}. Votes AGAINST: {b:,}.'
            meeting=z['symbol']+'-'+when
            d=dissent(f,b,rec)
            task=dict(task=tid,symbol=z['symbol'],cik=z['cik'],meeting=meeting,date=when,year=int(when[:4]),kind=kind,number=n,
                      target=target,rec=rec,F=f,A=b,winner=win(f,b),dissent=d,alert=int(d>.30),
                      proxy_acc=z['proxy_acc'],vote_acc=k,proxy_url=z['proxy_url'],vote_url=z['vote_url'],
                      proxy_date=z['proxy_date'],vote_date=z['vote_date'],proxy_sha=phash[z['proxy_acc']]['sha256'],vote_sha=rhash[k]['sha256'],
                      proxy_begin=int(match['begin']),proxy_end=int(match['end']),vote_offset=a['start'],idx=a['idx'],header_class='adjacent' if a['local'] else 'shared',
                      split='earlier' if when<'2025-01-01' else 'later',
                      pilot=int((z['symbol'],int(when[:4]),kind,n) in [('AAPL',2022,'PAY',3),('AAPL',2022,'SH',9),('CRM',2024,'PAY',5)]))
            tasks.append(task);data[tid]={'full':full,'source':row,'focus':focus,'proxy':match['evidence'],'agenda':a['label']}
        history.append({'report_id':z['id'],'date':when,'symbol':z['symbol'],'vote_acc':k,'proxy_acc':z['proxy_acc'],'candidate':len(cand.get(k,[])),'kept':len(tasks)-before})
    assert len(set(x['task'] for x in tasks))==len(tasks)
    assert len(seen)==487
    return tasks,data,history,miss
def sibling(t,bymeeting):
    others=[v for v in bymeeting[t['meeting']] if v['task']!=t['task']]
    if not others: return None
    return min(others,key=lambda a:(a['kind']!=t['kind'],abs(a['idx']-t['idx']),a['idx']))
def build(tasks,data):
    bymeet=defaultdict(list)
    for t in tasks:bymeet[t['meeting']].append(t)
    prompts=[]
    for t in tasks:
        sib=sibling(t,bymeet)
        t['sibling']=sib['task'] if sib else ''
        ev=data[t['task']]
        arms={'blind':'','advice':'','flipped':'','focus':ev['focus'],'full':ev['full']}
        if sib:arms['sibling']=data[sib['task']]['focus']
        for cond,txt in arms.items():
            inp=dict(t)
            if cond=='flipped': inp['rec']='FOR' if t['rec']=='AGAINST' else 'AGAINST'
            prompt=evidence(inp,cond,txt)
            prompts.append({'task':t['task'],'condition':cond,'prompt':prompt})
    return prompts
if __name__=='__main__':
    tasks,data,history,miss=construct()
    prompts=build(tasks,data)
    print('tasks',len(tasks),'paired meetings',len(history),'included',len(set(t['meeting'] for t in tasks)),'firms',len(set(t['symbol'] for t in tasks)))
    print('groups',Counter((x['split'],x['kind']) for x in tasks),'exclusions',Counter(x['why'] for x in miss))
    print('arms',Counter(x['condition'] for x in prompts))
    print('largest prompts',max(len(x['prompt']) for x in prompts),max(len(x['prompt']) for x in prompts if x['condition']!='full'))
    print('pilot cases',[x['task'] for x in tasks if x['pilot']])
    save(DATA/'items.jsonl',tasks);save(DATA/'inputs.jsonl',prompts);jdump(DATA/'evidence.json',data)
    writecsv(DATA/'items.csv',tasks);writecsv(DATA/'flow.csv',history);writecsv(DATA/'omissions.csv',miss)
