"""Issuer-disjoint full-return evaluation plus evidence-first prompt sensitivity."""
import json,os,sys,time,re,collections,concurrent.futures
from filings import D,DATA,lines,save,jdump,sha,writecsv
from generate import digest,runtime,stamp,execute,PROV,payload,valid
X=D/'external';Y=D/'sensitivity'
SYS2=("You are verifying a shareholder vote. Read the vote counts before making a decision. "
      "Do not infer the result from the board's recommendation. A return for another agenda item does not count. "
      "If the voting results for this specific target are absent or you cannot find both counts, output only MISSING. "
      "Otherwise copy only the numbers of votes for and against the target in this format: FOR=number AGAINST=number. "
      "Commas are allowed. Ignore abstentions and broker non-votes. Never invent a number.")
def alternate(row):
    user=row['prompt'].rsplit('\nReturn winner',1)[0]
    return {'task':row['task'],'condition':row['condition'],'prompt':user}
def request2(row):
    return {'messages':[{'role':'system','content':SYS2},{'role':'user','content':row['prompt']}],'seed':20261217,
       'temperature':0.0,'max_tokens':64,'stream':False}
def parse2(answer):
    s=answer.strip().strip(chr(96)).strip()
    if s.upper().rstrip('.')=='MISSING':return 'missing',None,None
    m=re.fullmatch(r'(?i)\s*FOR\s*=\s*(\d{1,3}(?:,\d{3})+|\d{1,16})\s*[,;| ]?\s*AGAINST\s*=\s*(\d{1,3}(?:,\d{3})+|\d{1,16})\s*\.?\s*',s)
    if not m:return 'malformed',None,None
    f,a=[int(v.replace(',','')) for v in m.groups()]
    if f+a<=0:return 'malformed',None,None
    return 'pair',f,a
def prep():
    Y.mkdir(exist_ok=True)
    keep={z['task'] for z in lines(DATA/'items.jsonl') if z['split']=='later'}
    items=[alternate(i) for i in lines(DATA/'inputs.jsonl') if i['task'] in keep and i['condition'] in ('advice','sibling','full')]
    save(Y/'inputs.jsonl',items)
    print('prompt sensitivity',collections.Counter(x['condition'] for x in items))
def group(xs):
    for slots,rule in [(8,lambda v:v['condition']!='full'),(2,lambda v:v['condition']=='full' and len(v['prompt'])<=5800),(1,lambda v:v['condition']=='full' and len(v['prompt'])>5800)]:
        ys=[v for v in xs if rule(v)]
        if ys:yield slots,ys
def physical(alias,rows,slots):
    h=PROV[alias]['sha256'];log=Y/(alias+'.jsonl')
    prev={k['call_id'] for k in lines(log)} if log.exists() else set()
    def ckey(r):return digest([alias,h,r['task'],r['condition'],request2(r)])
    jobs=[i for i in rows if ckey(i) not in prev]
    if not jobs:return
    print(stamp(),alias,'evidence-first',slots,len(jobs),flush=True)
    with runtime(alias,Y/(alias+'.log'),slots) as (client,base),log.open('a',encoding='utf-8',newline='\n') as out:
        def one(r):
            query=request2(r)
            a=client.post(base+'/v1/chat/completions',json=query,timeout=(6,180))
            if not a.ok:raise RuntimeError(str(a.status_code)+' '+a.text[:217])
            raw=a.json();q=raw['choices'][0];statement=q['message']['content']
            typ,f,b=parse2(statement)
            return dict(model=alias,call_id=ckey(r),task=r['task'],condition=r['condition'],time_utc=stamp(),response=statement,finish=q['finish_reason'],usage=raw['usage'],timings=raw['timings'],status=typ,for_votes=f,against_votes=b)
        with concurrent.futures.ThreadPoolExecutor(max_workers=slots) as pool:
            for j in range(0,len(jobs),64):
                for r in pool.map(one,jobs[j:j+64]):out.write(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n');out.flush()
                print(stamp(),alias,min(j+64,len(jobs)),'of',len(jobs),flush=True)
def campaign():
    frozen=json.loads((D/'protocol/external_lock.json').read_bytes())
    for k,h in frozen['files'].items():assert sha((D/k).read_bytes())==h,k
    for alias in sys.argv[1:] or PROV:
        for name,base in [('external',X),('sensitivity',Y)]:
            items=lines(base/'inputs.jsonl')
            for slots,rows in group(items):
                for attempt in range(3):
                    try:
                        if name=='external':execute(alias,rows,base,slots)
                        else:physical(alias,rows,slots)
                        break
                    except Exception as e:
                        print(str(e)[:215],flush=True)
                        if attempt==2:raise
                        slots=max(1,slots//2)
            final=lines(base/(alias+'.jsonl'))
            assert len(final)==len(items)==len({i['call_id'] for i in final})
            print(stamp(),name,alias,'completed',len(items),flush=True)
if __name__=='__main__':
    if '--prepare' in sys.argv:prep()
    else:campaign()
