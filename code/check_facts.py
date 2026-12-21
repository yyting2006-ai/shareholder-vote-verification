"""Independent numeric and source consistency checks. No model outputs."""
from html.parser import HTMLParser
import re,json,hashlib,sys,csv,collections,math
from pathlib import Path
from filings import D,RAW,DATA,lines,records,writecsv,jdump,sha
class ReadRows(HTMLParser):
    def __init__(self,s):
        super().__init__(convert_charrefs=True)
        self.units=[]; self.all=[]; self.active=None
        self.feed(s);self.close()
    def handle_starttag(self,tag,attrs):
        if tag=='tr':self.active=[]
    def handle_endtag(self,tag):
        if tag=='tr' and self.active is not None:
            self.units.append(' '.join(' '.join(self.active).split()));self.active=None
    def handle_data(self,data):
        self.all.append(data)
        if self.active is not None:self.active.append(data)
def nums(t):
    return [int(x.translate(str.maketrans('', '', ',.'))) for x in re.findall(r'(?<!\d)(?:\d{1,3}(?:,\d{3})+|\d{1,3}(?:\.\d{3}){2,}|\d{6,})(?!\d)',t)]
def occurs(a,l):
    return next((i for i in range(len(l)-len(a)+1) if l[i:i+len(a)]==a),None)
def match(s):return ' '.join(re.sub(r'[^a-z0-9 ]',' ',s.lower()).split())
def run():
    tasks=lines(DATA/'items.jsonl')
    ev=json.loads((DATA/'evidence.json').read_bytes())
    loc={t['accessionNumber']:RAW/t['path'] for t in records(DATA/'metadata.csv')}
    by=collections.defaultdict(list)
    for t in tasks:by[t['meeting']].append(t)
    checks=[]
    for m,rows in by.items():
        t=rows[0]
        vote=loc[t['vote_acc']].read_bytes();prx=loc[t['proxy_acc']].read_bytes()
        assert sha(vote)==t['vote_sha'] and sha(prx)==t['proxy_sha']
        parser=ReadRows(vote.decode('utf-8','replace'));full=' '.join(' '.join(parser.all).split())
        # Independently read document rows under Python's html.parser. Fall back to reading order.
        rownums=[nums(x) for x in parser.units];allnums=nums(full)
        # Recheck DEF evidence as literal row after punctuation removal.
        px=ReadRows(prx.decode('utf-8','replace'));rows0=set(match(v) for v in px.units);table=' '.join(match(v) for v in px.units)
        assert len(set((x['F'],x['A']) for x in rows))==len(rows)
        for x in rows:
            pair=[x['F'],x['A']]
            e=ev[x['task']];v=e['proxy']
            intext=occurs(pair,allnums) is not None
            inrow=any(occurs(pair,u)!=None for u in rownums)
            ptab=match(v) in rows0
            pseq=match(v) in table
            a=full.find(f"{x['F']:,}")
            left=full[max(0,a-400):a]
            right=full[a:a+96]
            h=bool(re.search(r'(?i)\bfor\b.{0,70}\bagainst\b',left) or re.search(r'(?i)\bFOR\b.{0,57}\bAGAINST\b',left[-35:]+right))
            order='local' if h else 'inspect'
            c='direct' if ptab else 'embedded' if pseq else 'inspect'
            assert x['winner']==('FOR' if x['F']>x['A'] else 'AGAINST')
            assert x['alert']==int(10*(x['A'] if x['rec']=='FOR' else x['F'])>3*sum(pair))
            checks.append({'task':x['task'],'issuer':x['symbol'],'year':x['year'],'tag':x['kind'],'return_pair':('row' if inrow else 'sequence' if intext else 'inspect'),'order':order,'proxy':c,
                      'vote_sha':x['vote_sha'],'proxy_sha':x['proxy_sha']})
    writecsv(DATA/'source_checks.csv',checks)
    rep={field:dict(collections.Counter(v[field] for v in checks)) for field in ('return_pair','order','proxy')}
    jdump(D/'qa/second_reader.json',rep);print(rep)
if __name__=='__main__':run()
