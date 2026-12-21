"""Resolve the 52 instances in which local column order was not visible to check_facts.py."""
from filings import *
import re
def run():
    ts=lines(DATA/'items.jsonl');ev=json.loads((DATA/'evidence.json').read_bytes())
    rr={x['task']:x for x in records(DATA/'source_checks.csv')}
    proof=[]
    for t in ts:
        z=rr[t['task']];s=ev[t['task']]['full']
        assert z['proxy']=='direct' and z['return_pair'] in ('row','sequence')
        if z['order']=='local':continue
        i=s.index(f"{t['F']:,}")
        h=list(re.finditer(r'(?i)\bfor\b.{0,95}\bagainst\b',s[:i]))
        if h:
            a=h[-1];evidence=s[max(0,a.start()-22):a.end()+44];method='shared order'
        else:
            text=s[i:i+122];assert re.search(r'(?i)shares in favor.+shares against',text)
            method='inline order';evidence=text
        proof.append({'task':t['task'],'order':method,'source':evidence})
    assert len(proof)==52
    writecsv(DATA/'column_followup.csv',proof)
    print(Counter(c['order'] for c in proof))
if __name__=='__main__':run()
