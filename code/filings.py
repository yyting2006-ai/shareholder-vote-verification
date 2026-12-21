"""Map public filings to evidence spans. All offsets refer to normalized HTML text."""
import re,csv,json,hashlib,sys,unicodedata
from pathlib import Path
from datetime import date
from collections import Counter, defaultdict
from lxml import html, etree
D=Path(__file__).resolve().parents[1]
RAW=D/'raw'
DATA=D/'data'
TEXT=D/'text'
TEXT.mkdir(exist_ok=True)
def sha(b):return hashlib.sha256(b).hexdigest()
def lines(p):
    return [json.loads(l) for l in Path(p).read_text('utf-8').splitlines() if l.strip()]
def records(p):
    with Path(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def writecsv(p,rows):
    if not rows: return
    with Path(p).open('w',encoding='utf-8',newline='') as out:
        w=csv.DictWriter(out,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def jdump(f,d):Path(f).write_text(json.dumps(d,ensure_ascii=False,indent=2)+"\n",encoding='utf-8')
def save(f,d):Path(f).write_text(''.join(json.dumps(x,ensure_ascii=False,separators=(',',':'))+'\n' for x in d),encoding='utf-8')
def norm(t):return ' '.join(unicodedata.normalize('NFKC',t).translate(str.maketrans({'\u200b':'','\ufeff':'','\u00ad':'','\u2010':'-','\u2011':'-','\u2013':'-', '\u2212':'-'})).split())
def docfile(p):
    b=(RAW/p).read_bytes()
    try:s=b.decode('utf-8')
    except UnicodeDecodeError:s=b.decode('cp1252','replace')
    root=html.fromstring(s.encode('utf-8'),parser=html.HTMLParser(encoding='utf-8',huge_tree=True))
    for e in root.xpath('//script|//style|//*[local-name()="ix:header"]|//*[contains(@style,"display:none")]'):
        if e.getparent() is not None:e.drop_tree()
    return root
def gettxt(p):
    f=TEXT/(Path(p).stem+'.txt')
    if not f.exists():
        t=norm(' '.join(docfile(p).itertext()))
        f.write_text(t,encoding='utf-8')
    return f.read_text('utf-8')
def key(r):return r['vote_acc']
def dated(t,ds):
    when=date.fromisoformat(ds)
    reg=rf'\b(?:{when.strftime("%B")}|{when.strftime("%b")}\.?)\s*0?{when.day}(?:st|rd|nd|th)?\s*,?\s*{when.year}\b'
    return bool(re.search(reg,t,flags=re.I))
def num(s):return int(s.replace(',','').replace('.',''))
DIG=r'(?:\d{1,3}(?:,\d{3}){1,4}|\d{1,3}(?:\.\d{3}){2,3}|\d{6,12})'
COUNT=re.compile(r'(?<![\d,.])'+DIG+r'(?!\d|,\d{3})')
HEAD=re.compile(r'\bfor\b.{0,55}?\bagainst\b',re.I)
PREV=re.compile(r'\b(?:for|against)\b.{0,15}?(?:abstention|abstain|broker)',re.I)
PAY=re.compile(r'(?:\bsay.{0,5}on.{0,5}pay\b|\b(?:compensation|remuneration)\b.{0,93}?\b(?:executive|named|NEOs?)\b|\b(?:executive|NEOs?)\b.{0,46}?\b(?:compensation|remuneration|pay)\b|\badvisory\b.{0,70}?\bcompensation\b)', re.I)
SHR=re.compile(r'(?:share|stock)[ -]?holders?[’\x27s ]*(?:[-:,.()\s]*(?:sponsored|submitted|advisory|non.binding)?[-:,.()\s]*)?(?:proposal|resolution|request|requisition)|(?:proposal|resolution).{0,25}(?:of|by|from) (?:an? |the )?(?:share|stock)holder', re.I)
FREQ=re.compile(r'frequenc|every (?:one|1|two|three|3) year|say.{0,3}when|one year.{0,30}two years',re.I)
def measure(v):
    a=PAY.search(v);b=SHR.search(v)
    if a and b:
        if b.start()<a.start() and a.start()-b.start()<180:return 'SH'
        return 'PAY' if a.start()>b.start() else 'SH'
    return 'PAY' if a else 'SH' if b else ''
def flag(h):
    return re.sub(' +',' ',re.sub(r'[0-9]+(?:\.[0-9]+)?\s*%|[\s()\[\],.*:;/|—\-]|\b(?:votes?|cast|of)\b',' ',h,flags=re.I)).strip()
def groupnum(t):
    """Consecutive vote-table entries, including vertical headings or percentage columns."""
    found=list(COUNT.finditer(t));groups=[]
    for m in found:
        if groups:
            gap=t[groups[-1][-1].end():m.start()]
            mid=re.sub(r'(?i)^\.00\b|(?<![\d.])\d{1,2}\.\d{1,2}(?!\s*%)\s*$|number of |in favor|shares? |of the voted shares|•|·','',gap)
            if len(gap)<80 and (not flag(mid) or re.fullmatch(r'(?:for|against|withheld|abstain(?:ed)?|abstentions?|broker non ?votes?|non ?votes?)',flag(mid),re.I)):
                groups[-1].append(m)
                continue
        groups.append([m])
    return [g for g in groups if len(g)>=2 and max(num(x[0]) for x in g)>100000]
def segment(t):
    groups=groupnum(t);prev=0;rows=[]
    for idx,g in enumerate(groups):
        s=g[0].start();e=g[-1].end();vals=[num(x[0]) for x in g]
        lx=t[prev:s].strip()
        lead=lx[-600:]
        head=t[max(s-1850,0):s]
        vertical='against' in t[g[0].end():g[1].start()].lower() or bool(re.search(r'(?i)for|favor',t[g[0].end():g[1].start()]) and re.search(r'(?i)against',t[g[1].end():g[1].end()+30]))
        a=list(HEAD.finditer(head));loc=s-(len(head)-a[-1].start()) if a else -1
        typ=measure(lead)
        if FREQ.search(lead) and (re.search(r'year.{0,33}year',lead,re.I) or (re.search(r'frequen',lead,re.I) and typ=='PAY')):typ='FREQ'
        rows.append(dict(idx=idx,prev=prev,start=s,end=e,context=lead,values=vals,raw=t[s:e],typ=typ,
              header=bool(a) or vertical,local=bool(HEAD.search(lead)) or vertical,headpos=loc))
        prev=e
    return rows
def read_votes():
    candidates=[];docs=[]
    for z in records(DATA/'pairs.csv'):
        if not (RAW/z['vote_path']).is_file():continue
        t=gettxt(z['vote_path']);r=segment(t)
        docs.append(dict(id=z['id'],acc=key(z),dateOK=dated(t,z['date']),annual=bool(re.search('annual (?:general )?meeting',t,re.I)),size=len(t),votes=len(r),pay=sum(x['typ']=='PAY' for x in r),sh=sum(x['typ']=='SH' for x in r),
                       sha256=sha((RAW/z['vote_path']).read_bytes()),text_sha=sha(t.encode())))
        for a in r:candidates.append(dict(id=z['id'],acc=key(z),**a))
    writecsv(DATA/'report_index.csv',docs);save(DATA/'rows.jsonl',candidates)
    print('Meetings',len(docs),'Rows',len(candidates),'date matched',sum(d['dateOK'] for d in docs))
    print('PAY candidates per report',Counter(x['pay'] for x in docs),'SH',sum(x['sh'] for x in docs))
    print('header vs local',Counter((x['typ'],x['header'],x['local']) for x in candidates if x['typ'] in ['PAY','SH']))
    print('Inspect missing or multiple pay',', '.join(x['id'][:9] for x in docs if x['pay']!=1)[:650])
if __name__=='__main__': read_votes()
