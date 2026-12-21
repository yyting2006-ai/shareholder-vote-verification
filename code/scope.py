"""Name eligible and comparator agenda items in written voting returns."""
import re,collections,sys
from filings import *
ITEM=re.compile(r'(?<![A-Za-z0-9.,])(?:(?:proposal|item|matter|resolution)\s*(?:(?:number|no)\.?\s*|#\s*)?[:#-]?\s*(?:\()?|(?:\(\s*|#\s*))(?P<id>[1-9]\d?)(?![\dA-Za-z]|\.\d)',re.I)
SHORT=re.compile(r'(?<![a-z\d.,])\(?([1-9]\d?)\s*[.):\-—](?![\d])\s+(?=[A-Za-z("“])',re.I)
CATEGORIES=re.compile(r'(?:election of (?:directors|director nominees)|independent (?:registered |public )?(?:public )?account(?:ant|ing)|auditor|ratif(?:y|ication)|(?:incentive|stock option|equity|stock purchase) plan|KPMG|pricewaterhouse|deloitte|(?:frequency of |frequency (?:with|for)|say.on.frequency)|bylaws?|certificate of incorporation|inspector of election)',re.I)
SHP=re.compile(r'(?:(?:share|stock)[- ]?holders?(?:[’\x27]s?)?\s+(?:(?:advisory|sponsored|submitted|non-binding|nonbinding)\s+)?(?:proposal|resolution|request)\b|(?:proposal|resolution).{0,23}?(?:by|from) (?:certain |a |the )?(?:share|stock)holder)',re.I)
ANNUAL=re.compile(r'(?i)annual (?:general |shareholders?[\x27’] |stockholders?[\x27’] )?meeting')
def agenda(a):
    l=a['context']
    hits=[(m.start(),m.end(),int(m.group(1))) for p in (ITEM,SHORT) for m in p.finditer(l) if int(m.group(1))<=35 and int(m.group(1))>=2]
    # Remove a preceding (different) resolution's recap, if the next item is named.
    hits.sort()
    if hits:
        last=hits[-1]
        if re.search(r'(?i)\b(?:proposal |item )?\d{1,2}[.:)]? (?:of |in )?(?:the )?(?:form|proxy|section)',l[last[0]:last[1]+21]) or re.search(r'(?i)part\s*$',l[:last[0]]):hits.pop()
    number=hits[-1][2] if hits else None
    while len(hits)>1 and hits[-1][2]==hits[-2][2]:hits.pop()
    b=l[hits[-1][0]:] if hits else l.split('•')[-1].strip()
    if not b:b=l
    if not hits:b=re.split(r'(?i)\. (?=advisory vote to approve|approval.{0,32}advisory|approval.{0,16}executive)',b)[-1]
    sh=bool(SHP.search(b)) or bool(re.search(r'(?i)(shareowner|share owner) proposal',b))
    pay=bool(PAY.search(b)) or bool(re.search(r'(?:advisory|non.binding).{0,70}(?:compensation|pay)|compensation.{0,50}(?:advisory|non.binding)',b,re.I))
    freq=bool(FREQ.search(b))
    cat=bool(CATEGORIES.search(b))
    if sh:topic='SH'
    elif pay and not freq and not cat:topic='PAY'
    else:topic=''
    if a['idx']==0 or re.search(r'not included in the.{0,12}proxy|Revisit Executive Pay Incentives',b,re.I):topic=''
    return topic,number,b
def subset():
    dd=collections.defaultdict(list)
    for a in lines(DATA/'rows.jsonl'):
        topic,n,b=agenda(a)
        if topic!='' and (topic=='PAY' or n):
            dd[a['acc']].append(dict(**a,kind=topic,number=n,label=b))
    return dd
def inventory():
    dd=subset()
    meta=records(DATA/'report_index.csv')
    flat=[];summary=[]
    for v in meta:
        vs=dd.get(v['acc'],[])
        counts=Counter(z['kind'] for z in vs)
        for x in vs:
            flat.append(dict(idx=x['idx'],id=x['id'],kind=x['kind'],number=x['number'],header=int(x['header']),local=int(x['local']),k=len(x['values']),label=x['label'],values=x['values']))
        summary.append(dict(id=v['id'],acc=v['acc'],pay=counts['PAY'],sh=counts['SH'],extracted=int(v['votes'])))
    writecsv(DATA/'candidate_scope.csv',flat);writecsv(DATA/'counts.csv',summary)
    print('N',len(meta),'pay',Counter(v['pay'] for v in summary),'sh',sum(v['sh'] for v in summary))
    print('other than one pay',', '.join(v['id'][:-6]+':'+str(v['pay']) for v in summary if v['pay']!=1))
    print('headers',Counter((x['kind'],x['header'],x['local']) for x in flat))
    print('repeated',sum(y>1 for y in Counter((x['id'],x['number']) for x in flat if x['kind']=='SH').values()))
    print('numeric fields',Counter(x['k'] for x in flat))
if __name__=='__main__': read_votes();inventory()
