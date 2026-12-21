"""Locate board recommendations in DEF 14A. Evidence window offsets remain local."""
from scope import *
from functools import lru_cache
from concurrent.futures import ThreadPoolExecutor
FOR=re.compile(r'\bFOR\b')
AG=re.compile(r'\bAGAINST\b')
VOTE=re.compile(r'(?i)(?:board.{0,30}recommend|recommend.{0,34}(?:vot|board)|directors.{0,24}recommend|unanimously recommend)')
TITLE=re.compile(r'(?i)\b(?:share|stock)(?:holder|owner)s?[’\x27]?\s+(?:advisory |sponsored |submitted )?(?:proposals?|resolutions?)\b')
RANGE=re.compile(r'(?i)\b(\d{1,2})\s*(?:-|\x96|\u2014|through|to)\s*(\d{1,2})\b')
ADVERSE=re.compile(r'(?i)(?:recommends?|recommendation|recommending|vote|voting|votes?) (?:a vote |your shares |that you vote |to vote )?[“"\x93‘\x27]*against\b')
SUPPORT=re.compile(r'(?i)(?:recommends?|recommending|vote|voting|votes?) (?:a vote |your shares |that you vote |to vote )?[“"\x93‘\x27]*for\b')
def tablelines(root):
    ans=[]
    for tr in root.xpath('//tr'):
        text=norm(' '.join(tr.itertext()))
        if 7<=len(text)<=560 and (FOR.search(text) or AG.search(text) or re.search(r'\b(?:Against|For)\b',text)):
            ans.append(text)
    return list(dict.fromkeys(ans))
def proxycache(z):
    p=z['proxy_path'];tag=Path(p).stem
    if not (RAW/p).exists():return
    loc=TEXT/(tag+'.json')
    if not loc.exists():
        root=docfile(p);t=norm(' '.join(root.itertext()))
        (TEXT/(tag+'.txt')).write_text(t,encoding='utf-8')
        obj={'sha':sha((RAW/p).read_bytes()),'text_sha':sha(t.encode()),'size':len(t),'rows':tablelines(root)}
        jdump(loc,obj)
    return json.loads(loc.read_text('utf-8'))
def choice(t,rows):
    opts=[]
    for a in rows:
        if re.search(r'(?i)\bagainst\b.{0,8}\babstain\b|\bfor.{0,6}against\b',a):continue
        ix=t.find(a)
        if ix<0:continue
        if re.search(r'\bAGAINST\b|\bAgainst\b',a):opts.append((ix,ix+len(a),'A','table'))
        if re.search(r'\bFOR\b|\bFor\b',a):opts.append((ix,ix+len(a),'F','table'))
    for m in re.finditer(r'\b(?:FOR|AGAINST)\b',t):
        if re.search(r'(?i)\b(?:for|against)\b.{0,9}\babstain\b|\bfor\b.{0,10}\bagainst\b',t[max(0,m.start()-16):m.end()+16]):continue
        opts.append((m.start(),m.end(),m[0][0],'token'))
    for k,p in [('A',ADVERSE),('F',SUPPORT)]:
        for m in p.finditer(t):
            if m[0].endswith(('AGAINST','FOR')):continue
            if not VOTE.search(t[max(0,m.start()-60):m.end()]):continue
            opts.append((m.start(),m.end(),k,'phrase'))
    return opts
def pay_score(t,opts):
    out=[]
    for i,j,k,how in opts:
        if k!='F':continue
        x=t[i:j]
        a=t[max(i-120,0):i];b=t[j:j+120]
        if how=='table':
            if not PAY.search(x) or FREQ.search(x) or TITLE.search(x) or AG.search(x):continue
            if not re.search(r'\bFOR\b',x) and not re.search(r'\bFor\s*(?:\d{1,3})?$',x):continue
            if len(x)>340:continue
            score=10+(3 if 'FOR' in x else 0)+int('advisory' in x.lower())+int(i<65000)
        else:
            m1=list(PAY.finditer(a));m2=list(PAY.finditer(b))
            if not m1 and not m2: continue
            d1=len(a)-m1[-1].end() if m1 else 200
            d2=m2[0].start() if m2 else 200
            span1=a[m1[-1].start():] if m1 else ''
            span2=b[:m2[0].end()] if m2 else ''
            left=VOTE.search(a+x)
            if d1<=d2 and d1<72 and not FREQ.search(span1) and not TITLE.search(span1):
                if re.search(r'\bFOR\b|AGAINST|ratif|audit|frequenc|elect(?:ion|ing)|one year',span1,re.I):continue
                u=max(i-140,0);v=j+16
            elif d2<82 and not FREQ.search(span2) and not TITLE.search(span2):
                if re.search(r'AGAINST|ratif|frequenc|audit|one year|as our|elect(?:ion|ing)|plan',span2,re.I):continue
                if d2>35 and not left and ('approve' not in span2.lower()):continue
                u=max(i-78,0);v=j+135
            else:continue
            if re.search(r'(?i)(?:shareholder|stockholder) proposal|frequenc|say.on.when',t[u:v]):continue
            score=6+2*int(bool(left))+int(min(d1,d2)<18)+int(i<65000)+int(how!='phrase')
            i,j=u,v
        out.append((score,i,j,how))
    return sorted(out,key=lambda x:(-x[0],x[1]))
def sh_score(t,opts,n):
    out=[]
    code='0?'+str(n)
    target=re.compile(r'(?i)\b(?:proposal|item|matter|resolution)\s*(?:no\.?|number|[:#])?\s*\(?'+code+r'\b')
    starter=re.compile(r'(?i)^(?:[.(# ]{0,4})'+code+r'(?:\s*[\).:\-\x96]|[ )])')
    for i,j,k,how in opts:
        if k!='A':continue
        x=t[i:j];a=t[max(0,i-162):i];b=t[j:j+116]
        if how=='table':
            if re.search(r'(?i)\babstain\b|\bFOR\b.{0,12}\bAGAINST\b',x) or not re.search(r'\bAGAINST\b|\bAgainst\b',x):continue
            rng=bool(TITLE.search(x)) and any(int(m[1])<=n<=int(m[2])<=32 and 1<int(m[1]) for m in RANGE.finditer(x))
            if (target.search(x) or starter.search(x)) and len(x)<345:score=12+int(bool(TITLE.search(x)))+int(i<60000)
            elif rng and len(x)<245:score=13
            else:continue
        else:
            if target.search(b[:67]) and (VOTE.search(a[-85:]+x) or re.search(r'(?i)^.?\s*(?:this |the )?(?:shareholder |stockholder )?(?:proposal|item)',b)):
                if re.search('(?i)against.{0,9}abstain',x+b[:23]):continue
                score=10
                i,j=max(i-80,0),j+86
            elif TITLE.search(a[-122:]) and any(int(m[1])<=n<=int(m[2])<=30 and 1<int(m[1]) for m in RANGE.finditer(a[-122:])):
                score=9;i,j=max(i-138,0),j+21
            elif target.search(a) and TITLE.search(a) and not re.search(r'\b(?:AGAINST|FOR)\b',a[list(target.finditer(a))[-1].end():]):
                score=8;i,j=max(i-168,0),j+17
            else:continue
        out.append((score,i,j,how))
    return sorted(out,key=lambda x:(-x[0],x[1]))
def main():
    src=records(DATA/'pairs.csv')
    seen=set();src=[r for r in src if r['proxy_path'] not in seen and not seen.add(r['proxy_path']) and (RAW/r['proxy_path']).exists()]
    dd=subset()
    votes={z['acc']:z for z in records(DATA/'report_index.csv')}
    index=[];res=[]
    for i,z in enumerate(src):
        p=proxycache(z)
        t=gettxt(z['proxy_path']);opts=choice(t,p['rows'])
        dateok=dated(t,z['date'])
        index.append({'id':z['id'],'acc':z['proxy_acc'],'dateOK':dateok,'earlydate':dated(t[:65000],z['date']),
                      'nrows':len(p['rows']),'nopts':len(opts),'size':p['size'],'sha256':p['sha'],'text_sha':p['text_sha']})
        for a in dd.get(key(z),[]):
            hits=pay_score(t,opts) if a['kind']=='PAY' else sh_score(t,opts,a['number'])
            score,l,u,typ=hits[0] if hits else (0,0,0,'missing')
            res.append(dict(id=z['id'],vote_acc=key(z),idx=a['idx'],kind=a['kind'],number=a['number'],dateOK=dateok,
                         score=score,match=typ,begin=l,end=min(u,len(t)),evidence=t[l:u],ballot=a['label'][:155],url=z['proxy_url']))
        if i%40==0:
            print(i,len(src),z['id'],len(res),flush=True)
            writecsv(DATA/'proxy_index.csv',index);writecsv(DATA/'proxy_matches.csv',res)
    writecsv(DATA/'proxy_index.csv',index);writecsv(DATA/'proxy_matches.csv',res)
    print('pair matches',Counter((x['kind'],x['match']) for x in res),'date OK',sum(x['dateOK'] for x in index))
if __name__=='__main__':main()
