"""Find candidate passages, without the primary roster's row or table tests.
Review snippets and code explicit exceptions with accession and reason before inference.
"""
from filings import *
from meeting import CAL, occurrences
from datetime import timedelta
from pathlib import Path
from collections import defaultdict
X=D/'external'
WORDS=re.compile(r'(?i)\b(?:compensation|remuneration|say[ -]?on[ -]?pay|executive pay)\b')
NUMBER=re.compile(r'(?<![\d,])(?:\d{1,3}(?:,\d{3})+|\d{6,})(?![\d,])')
def section(t):
    # start from the filing heading, never from the matched outcome
    a=list(re.finditer(r'(?i)5\.07[ .,:—–-]{0,12}(?:submission|matters)',t))
    if not a:a=list(re.finditer(r'(?i)submission of matters to a vote',t))
    if not a:return t
    pos=a[0].start()
    end=re.search(r'(?i)signatures?\s+(?:pursuant|in accordance)|item 9\.01.{0,22}financial',t[pos+460:])
    return t[pos:pos+460+end.start()] if end else t[pos:]
def finder(t):
    out={}
    for m in WORDS.finditer(t):
        after=t[m.start():m.start()+720]
        hits=[x for x in NUMBER.finditer(after) if int(x[0].replace(',',''))>=100000]
        if len(hits)<2:continue
        f,a=hits[0],hits[1]
        if a.end()-f.start()>132:continue
        before=t[max(0,m.start()-129):m.start()+f.start()]
        if not re.search(r'(?i)executive|say[ -]?on[ -]?pay|advisory|non-?binding|NEO',before):continue
        score=(4*int('advisory' in before.lower())+3*int('executive' in before.lower())+2*int('named' in before.lower())+
               2*int(bool(re.search(r'(?i)\bfor\b',before[-160:]+after[f.start():a.start()])))+
               2*int(bool(re.search(r'(?i)\bagainst\b',before[-160:]+after[f.start():a.end()+24])))-
               6*int(bool(re.search(r'(?i)frequen|every year|[123] year.{0,18}[123] year|ratif|shareholder proposal|stockholder proposal|clawback',before[-215:])))-
               6*int(bool(re.search(r'(?i)director nominee|nominees|elect(?:ion|ed)|director candidates|non-employee|appointment of|annual incentive|officer transition',before[-165:])))-
               2*int(f.start()>365))
        pos=m.start()+f.start()
        cand=dict(score=score,start=pos,F=int(f[0].replace(',','')),A=int(a[0].replace(',','')),
           vote_evidence=before[-340:]+after[f.start():a.end()+66])
        if pos not in out or score>out[pos]['score']:out[pos]=cand
    return sorted(out.values(),key=lambda x:(-x['score'],x['start']))
def suggestion(t):
    # Locate affirmative recommendation sentences, table cells and prose, not only table rows.
    out=[]
    for m in re.finditer(r'\bFOR\b|(?i:\b(?:vote|voting|voted|recommend)\s*[“"\x93]*for\b)|\bFor\b',t):
        p=t[max(0,m.start()-180):m.start()];q=t[m.end():m.end()+188]
        candidates=list(WORDS.finditer(p))+list(WORDS.finditer(q))
        if not candidates:continue
        anchor=re.search(r'(?i)board.{0,36}recommend|recommend.{0,39}(?:vote|voting|shareholder|stockholder)',p[-95:]+m[0])
        for side,s in [('left',p),('right',q)]:
            hits=list(WORDS.finditer(s))
            if not hits:continue
            u=hits[-1] if side=='left' else hits[0]
            delta=len(s)-u.end() if side=='left' else u.start()
            scope=s[max(0,u.start()-80):] if side=='left' else s[:u.end()+60]
            gap=s[u.end():] if side=='left' else s[:u.start()]
            if delta>124:continue
            if re.search(r'(?i)ratif|elect|appointment|against|\bFOR\b|frequency|one year|\bpage\b.{0,9}(?:proposal|item)',gap):continue
            score=2*int(bool(anchor))+3*int(bool(re.search('(?i)executive|NEO',scope)))+4*int(bool(re.search('(?i)say.{0,4}on.{0,4}pay|advisory',scope)))+2*int(bool(re.search('(?i)approv',scope)))+int(m.start()<38000)+int(m[0]=='FOR')+int(delta<25)
            score-=6*int(bool(re.search(r'(?i)frequenc|stockholder proposal|shareholder proposal|severance|performance awards?|short.term cash|compensation committee meeting|NEO.?s other|golden parachute',scope)))
            if side=='right' and not anchor and delta>26:score-=2
            if side=='left' and delta>48:score-=3
            start=max(0,m.start()-(154 if side=='left' else 80));end=m.end()+(161 if side=='right' else 58)
            out.append(dict(score=score,offset=m.start(),begin=start,end=end,px_evidence=t[start:end]))
    return sorted(out,key=lambda x:(-x['score'],x['begin']))
def joint(q,p,v):
    from datetime import date
    d0=date.fromisoformat(q['vote_date'])
    ds=[d for d,i in occurrences(v) if -21<=(d-d0).days<=0]
    top=Counter(d for d,i in occurrences(p[:70000]) if d in ds)
    if not top:top=Counter(d for d,i in occurrences(p) if d in ds)
    if not top:return ''
    return top.most_common(1)[0][0].isoformat()
def collect():
    rows=[];memo=[]
    for z in records(X/'pairs.csv'):
        if not (RAW/z['vote_path']).is_file():continue
        t=gettxt(z['vote_path']);v=section(t)
        f=finder(v);candidate=f[0] if f else {}
        ext=gettxt(z['proxy_path']) if (RAW/z['proxy_path']).exists() else ''
        g=suggestion(ext);b=g[0] if g else {}
        rows.append(dict(id=z['symbol'],position=z['position'],date=joint(z,ext,t) if ext else '',fire=z['vote_acc'],prx=z['proxy_acc'],chars=len(v),
                vscore=candidate.get('score'),finds=len(f),F=candidate.get('F'),A=candidate.get('A'),vote_evidence=candidate.get('vote_evidence'),
                pscore=b.get('score'),px_evidence=b.get('px_evidence')))
        memo.append(dict(source=z,results=f,proxy=g[:8]))
    writecsv(X/'passages.csv',rows);save(X/'passages.jsonl',memo)
    print(len(rows),'dated',sum(bool(z['date']) for z in rows),'votes',sum(bool(z['F']) for z in rows),'rec',sum(bool(z['px_evidence']) for z in rows))
    print('review vote',[z['id'] for z in rows if (z['vscore'] or 0)<8 or z['finds']>1])
    print('review px',[z['id'] for z in rows if (z['pscore'] or 0)<10 and z['date']])
if __name__=='__main__':collect()
