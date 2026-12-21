"""Freeze the verified outside cohort and its full-passage requests."""
from external_verify import *
import datetime as dt
# Stated ranges index the same normalized DEF 14A strings as the verification file.
# These anchors replace weak automated co-occurrences (adjacent proposals, footers etc.).
ANCHORS={'TXT':(226563,226885),'JCI':(15908,16049),'CSX':(188097,188935),
 'WEC':(149361,149502),'VMRK':(225538,225677),'PNC':(34007,34242),
 'SMCI':(3035,3248),'PPL':(108006,108211),'KEY':(432997,433245),'SRE':(13790,13956),
 'AEP':(13705,13864),'DOW':(27943,28101),'HBAN':(181529,181732),'TEL':(240370,241452),
 'WAT':(84588,87100),'NXPI':(132021,132180),'DPZ':(17641,17772),
 'STZ':(246853,247082),'SYF':(7748,7978),'DTE':(112382,112553)}
def finish():
    frame=records(X/'frame.csv')
    base=records(X/'verification.csv');items=[];ev={};entries=[];tasks=[]
    for r in base:
        s=r['symbol'];uid=s+'-'+r['date']+'-PAY'
        z=next(e for e in records(X/'pairs.csv') if e['vote_acc']==r['vote_acc'] and e['proxy_acc']==r['proxy_acc'])
        p=gettxt(r['proxy_file']);t=gettxt(r['vote_file']);b=section(t)
        assert dated(p,r['date']) and dated(t,r['date']) and z['proxy_date']<r['date']<=z['vote_date']
        l,u=ANCHORS.get(s,(int(r['start']),int(r['finish'])))
        if s not in ANCHORS:l=max(0,l-145);u=min(len(p),u+80)
        advice=p[l:u]
        assert re.search(r'\bfor\b',advice,re.I),s
        f,a=int(r['F']),int(r['A'])
        assert a>0 and f>0 and f!=a
        # Board support was read in the proxy, never inferred from the majority.
        m=dict(task=uid,symbol=s,cik=z['cik'],meeting=uid[:-4],date=r['date'],year=2026,kind='PAY',number=None,
              target='Advisory vote on named executive officer compensation',rec='FOR',F=f,A=a,winner='FOR' if f>a else 'AGAINST',
              dissent=a/(f+a),alert=int(10*a>3*(f+a)),proxy_acc=r['proxy_acc'],vote_acc=r['vote_acc'],
              proxy_url=z['proxy_url'],vote_url=z['vote_url'],proxy_date=z['proxy_date'],vote_date=z['vote_date'],
              proxy_sha=sha((RAW/z['proxy_path']).read_bytes()),vote_sha=sha((RAW/z['vote_path']).read_bytes()),
              proxy_begin=l,proxy_end=u,vote_offset=t.index(b)+int(r['return_offset']),idx=None,header_class='external',
              split='external',pilot=0,sibling='')
        items.append(m)
        ev[uid]={'full':b,'proxy':advice,'tally':r['raw'],'note':r['note']}
        entries.append({'task':uid,'condition':'full','prompt':evidence(m,'full',b)})
    ids=set(c['symbol'] for c in items)
    exclusions=[]
    for x in frame:
        s=x['symbol']
        if s not in ids:exclusions.append(dict(**x,reason=EXCLUDE.get(s,'no pair in filing window')))
    assert len(items)==len(ids) and len(ids)+len(exclusions)==200 and not (ids&{s['symbol'] for s in records(DATA/'universe.csv')})
    assert len(items)==190 and sum(1 for m in items if m['year']!=int(m['date'][:4]))==0
    writecsv(X/'items.csv',items);save(X/'items.jsonl',items);save(X/'inputs.jsonl',entries);jdump(X/'evidence.json',ev);writecsv(X/'excluded.csv',exclusions)
    print('outside',len(items),'positive',sum(x['alert'] for x in items),'against',sum(x['winner']=='AGAINST' for x in items),'longest input',max(len(v['prompt']) for v in entries))
    print('exclusions',[(x['symbol'],x['reason']) for x in exclusions])
    print('date fix',[(q['symbol'],q['date']) for q in items if q['date']!=next(z['meeting_v'] for z in records(X/'pairs.csv') if z['vote_acc']==q['vote_acc'])])
if __name__=='__main__':finish()
