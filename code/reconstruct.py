"""Rebuild the exact original inputs from public filing HTML. No models required.
Default: audit local material. --fetch to collect absent originals. --manifest is a one-time authoring step.
"""
from filings import *
from generate import evidence
from assemble import build
from extra import alternate
from collect import download
from functools import lru_cache
import argparse

def hashes():
    return {p:h for src in ['locked','external_lock','flip_lock','followup_lock','reserve_cases_lock','mid_cases_lock'] for p,h in json.loads((D/'protocol'/f'{src}.json').read_bytes())['files'].items()}
def committed(path,txt):
    """Generate a file only if it would be an exact byte-level match."""
    key=path.relative_to(D).as_posix();hk=hashes()[key]
    buffer=txt.encode('utf8')
    for b in [buffer,buffer.replace(b'\n',b'\r\n')]:
        if sha(b)==hk:
            if path.exists():assert path.read_bytes()==b,key
            else:
                path.parent.mkdir(exist_ok=True);path.write_bytes(b)
            print('verified',key,len(b))
            return
    raise ValueError('Source mismatch for '+key+'. Check the published HTML and package versions.')
def seq(path,xs):
    committed(path,''.join(json.dumps(x,ensure_ascii=False,separators=(',',':'))+'\n' for x in xs))
def donors(t):
    return t['vote_acc'].replace('-','')+'.htm',t['proxy_acc'].replace('-','')+'.htm'
def manifests():
    allfiles={};maps=[]
    for base in [DATA,D/'external',D/'reserve',D/'mid']:
        ev=json.loads((base/'evidence.json').read_bytes())
        for c in lines(base/'items.jsonl'):
            k=c['task'];a,b=donors(c)
            for path,purpose in [(a,'vote'),(b,'proxy')]:
                allfiles[path]=dict(file=path,url=c[purpose+'_url'],sha256=c[purpose+'_sha'],kind=purpose)
            body=gettxt(a);proxy=gettxt(b)
            fields={'task':k,'project':base.name,'note':ev[k].get('note','')}
            for name in ['full','proxy','source','agenda','tally']:
                v=ev[k].get(name,'')
                left=(proxy if name=='proxy' else body).index(v) if v else 0
                fields[name+'_start']=left;fields[name+'_end']=left+len(v)
            maps.append(fields)
    meta={z['proxy_acc']:z for z in records(DATA/'pairs.csv')}
    ix={z['acc']:z for z in records(DATA/'proxy_index.csv')}
    for z in records(DATA/'followup.csv'):
        h=z['after_proxy'];file=meta[h]['proxy_path']
        if file not in allfiles:allfiles[file]=dict(file=file,url=meta[h]['proxy_url'],sha256=ix[h]['sha256'],kind='proxy')
    writecsv(DATA/'fetch.csv',[allfiles[x] for x in sorted(allfiles)])
    writecsv(DATA/'offsets.csv',maps)
    print(len(allfiles),'source HTML files,',len(maps),'indexed proposals')
def collect_files(fetch):
    urls=records(DATA/'fetch.csv');RAW.mkdir(exist_ok=True)
    for j,c in enumerate(urls):
        if j%100==0:print(j,'/',len(urls),flush=True)
        path=RAW/c['file']
        if not path.exists() and fetch:
            assert c['url'].startswith('https://www.sec.gov/Archives/edgar/data/') and re.fullmatch(r'\d+\.htm',c['file'])
            download(c['url'],c['file'])
        if not path.exists():raise FileNotFoundError('Missing '+str(path)+'. --fetch retrieves filings when a SEC_USER_AGENT is configured.')
        assert sha(path.read_bytes())==c['sha256'],c['url']
@lru_cache(maxsize=5)
def text(path):
    return gettxt(path)
def rematerialize():
    z={q['task']:q for q in records(DATA/'offsets.csv')}
    for base in [DATA,D/'external',D/'reserve',D/'mid']:
        items=lines(base/'items.jsonl');ev={}
        main=base==DATA
        for c in items:
            k=c['task'];vote,proxy=donors(c)
            m=z[k];assert m['project']==base.name
            def cut(s):
                t=text(proxy if s=='proxy' else vote)
                return t[int(m[s+'_start']):int(m[s+'_end'])]
            if main:
                a=cut('agenda')
                focus=a+f" | Votes FOR: {c['F']:,}. Votes AGAINST: {c['A']:,}."
                ev[k]=dict(full=cut('full'),source=cut('source'),focus=focus,proxy=cut('proxy'),agenda=a)
            else:
                ev[k]=dict(full=cut('full'),proxy=cut('proxy'),tally=cut('tally'),note=m['note'])
        committed(base/'evidence.json',json.dumps(ev,ensure_ascii=False,indent=2)+'\n')
        if not main:
            seq(base/'inputs.jsonl',[dict(task=t['task'],condition='full',prompt=evidence(t,'full',ev[t['task']]['full'])) for t in items]);continue
        xs=build(items,ev);seq(base/'inputs.jsonl',xs)
        index={t['task']:t for t in items}
        seq(D/'sensitivity/inputs.jsonl',[alternate(j) for j in xs if index[j['task']]['split']=='later' and j['condition'] in ('advice','sibling','full')])
        sel=set(sorted(index,key=lambda k:sha(('repeat-v1|'+k).encode()))[:212])
        repeats=[]
        for r in xs:
            if r['condition'] not in ('full','focus'):continue
            tid=r['task'];condition=r['condition'];orig=r['prompt'];side=index[tid]['rec']
            rev='AGAINST' if side=='FOR' else 'FOR'
            bid='Pre-meeting proxy statement (DEF 14A) | Board recommendation: '
            repeats.append(dict(task=tid,condition=condition+'_flip',prompt=orig.replace(bid+side,bid+rev,1)))
            if tid in sel:repeats.append(dict(task=tid,condition=condition+'_repeat',prompt=orig))
        seq(D/'intervention/inputs.jsonl',repeats)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--fetch',action='store_true');ap.add_argument('--manifest',action='store_true')
    args=ap.parse_args()
    if args.manifest:manifests()
    collect_files(args.fetch)
    rematerialize()
    for rec in records(D/'external/corroboration.csv'):
        r=next(x for x in lines(D/'external/items.jsonl') if x['task']==rec['task'])
        s=text(donors(r)[1])[int(rec['begin']):int(rec['end'])]
        assert sha(s.encode())==rec['sha'] and r['rec']==rec['rec']
    print('alternative recommendation positions verified')
