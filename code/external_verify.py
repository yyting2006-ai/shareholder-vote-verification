"""Pair CEO compensation advice with the filed result in the outside cohort.
This source path has no dependency on scope.py, readout.py or any predictions.
"""
from external_read import *
from generate import evidence
from check_facts import ReadRows,nums,occurs
VFIX={
'RJF':(152570409,8470583,'A broker non-vote count precedes the result. Use the row after Votes Cast.'),
'ED':(232983258,18797124,'The earlier number describes directors. Read the executive compensation result in paragraph (d).'),
'CPT':(85323173,5941847,'Use Affirmative and Negative below the advisory pay heading, not the trustees.'),
'AJG':(200825370,18035501,'The pay row follows directors and uses the heading Say-on-Pay.'),
'AFL':(1082304402,43858310,'The meeting quorum precedes the votes. Read agenda item 2.'),
'NCLH':(233387448,38145401,'Use the pay row in item 2, excluding frequency and the plan amendment.'),
}
EXCLUDE={'SKYD':'no linked annual pay vote in Item 5.07','COIN':'no advisory pay tally in Item 5.07',
 'ARES':'no advisory pay tally in Item 5.07','TKO':'no advisory pay tally in Item 5.07',
 'CRWD':'no advisory pay tally in Item 5.07','KLAC':'fractional ballot weights outside integer schema'}
def find_recommendation(p):
    pat=r'(?i)(?:\b(?:board|directors|management)\b.{0,70}?\brecommend\w*|\brecommends?\b|\brecommendation\s*[:.]?)\s*.{0,60}?\bfor\b'
    out=[]
    for m in re.finditer(pat,p):
        pos=m.end();body=m[0]
        body2=p[pos:pos+172]
        ok=re.search(r'(?i)executive.{0,29}(?:pay|compensation)|compensation (?:paid|of|awarded|disclosed|for|as|program)|say.{0,4}on.{0,4}pay|advisory.{0,35}compensation|pay of our',body2)
        if not ok:continue
        tail=body2[:ok.end()+60]
        if re.search(r'(?i)\bagainst\b|nominee|auditor|ratif|elect|accounting|frequency|each director|compensation commit|committee|retirement|long.term incentive|director compensation|stock incentive|performance award|\bfor\b(?=.{0,5}[0-9]{4})',body2[:ok.end()]):continue
        if re.search(r'(?i)compensation committee|practices|severance|advisor group',body):continue
        points=8+3*bool(re.search('(?i)vote',body))+2*bool(re.search('(?i)board',body))+2*bool(re.search('(?i)approv|advisory|say.on.pay',tail))+bool(body.endswith('FOR'))
        out.append((points,m.start(),pos+len(tail),'sentence'))
    pat=r'(?i)\b(?:executive.{0,18}compensation|compensation of .{0,45}executive officers|compensation.{0,16}NEO[Ss]?|say.{0,4}on.{0,4}pay)\b'
    for m in re.finditer(pat,p):
        before=p[max(0,m.start()-97):m.start()];tail=p[m.end():m.end()+171]
        ok=re.search(r'\bFOR\b|\bFor\b|(?i:\bvote for\b)',tail)
        if not ok:continue
        span=tail[:ok.start()];after=tail[ok.end():ok.end()+12]
        if re.search(r'(?i)elect|appoint|frequen|ratif|AGAINST|committee|pay for performance|retir|audit|equity|performance|during|subsequent|acquisition|director(s)? remuneration|determin',span):continue
        if not re.search('(?i)approv|advisory|say.{0,5}on.{0,5}pay|recommend',before+m[0]+span):continue
        if re.search(r'(?i)^\s*(?:20\d\d|all nominees|non.employee|individual|other|the year|the fiscal)',after):continue
        points=8+3*(len(span)<10)+3*bool(re.search('(?i)recommend|vote$',span))+2*bool(re.search('(?i)advisory',before))+2*(m.start()<36000)
        out.append((points,max(0,m.start()-84),m.end()+ok.end()+12,'heading'))
    out.sort(key=lambda o:(-o[0],o[1]))
    return out
def verify():
    memo=lines(X/'passages.jsonl')
    allrows=records(X/'passages.csv')
    out=[];manual=[]
    for i,(r,c) in enumerate(zip(allrows,memo)):
        z=c['source'];s=z['symbol']
        if s in EXCLUDE or not r['date'] or (s=='OMC' and r['date']<'2026-02'):continue
        t=gettxt(z['vote_path']);v=section(t);p=gettxt(z['proxy_path'])
        if s in VFIX:
            f,a,why=VFIX[s]
        else:
            f=int(r['F']);a=int(r['A']);why='signal nearest to candidate tally'
        ff=f'{f:,}' if f'{f:,}' in v else str(f)
        aa=f'{a:,}' if f'{a:,}' in v else str(a)
        left=v.index(ff);right=v.index(aa,left+len(ff))+len(aa)
        assert right-left<164
        angle=ReadRows((RAW/z['vote_path']).read_bytes().decode('utf-8','replace'))
        assert occurs([f,a],nums(' '.join(angle.all))) is not None
        options=find_recommendation(p)
        if options:
            score,j,k,how=options[0];adv=p[j:k]
        else:score,j,k,how,adv=0,0,0,'missing',''
        out.append(dict(symbol=s,position=z['position'],date=r['date'],pstatus=how,score=score,start=j,finish=k,px=adv,
                    F=f,A=a,note=why,raw=v[max(0,left-250):right+65],return_offset=left,
                    proxy_acc=z['proxy_acc'],vote_acc=z['vote_acc'],proxy_file=z['proxy_path'],vote_file=z['vote_path'],
                    proxy_url=z['proxy_url'],vote_url=z['vote_url']))
        manual.append(dict(symbol=s,options=[(a[0],a[1],p[a[1]:a[2]]) for a in options[:6]],original=c['proxy'][:2]))
    writecsv(X/'verification.csv',out);save(X/'anchors.jsonl',manual)
    print(len(out),Counter(z['pstatus'] for z in out))
    print([(e['symbol'],e['score']) for e in out if e['score']<12])
if __name__=='__main__':verify()
