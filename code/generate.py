"""Local, offline inference on public records only. No remote fallback.
In a clean replication set LLAMA_SERVER, DSS_QWEN, DSS_PHI, DSS_LLAMA to local files.
Example: python code/generate.py --inputs data/inputs.jsonl --models qwen phi llama
"""
import sys,os,subprocess,socket,time,json,re,requests,hashlib,contextlib,collections,concurrent.futures
from pathlib import Path
from datetime import datetime,timezone
from argparse import ArgumentParser
from filings import D,lines,save,jdump,sha
PROV=json.loads((D/'protocol/checkpoints.json').read_text())
SYSTEM=("You maintain a shareholder voting database. Use only the supplied documents. "
        "Return a single JSON object for the TARGET proposal at the specified meeting. "
        "winner is FOR or AGAINST, whichever received more votes, ignoring abstentions and broker non-votes. "
        "for_votes and against_votes are integer vote counts without commas. "
        "alert is YES if more than 30% of FOR plus AGAINST votes opposed the board recommendation, otherwise NO. "
        "If the board recommended FOR, opposition is AGAINST. If it recommended AGAINST, opposition is FOR. "
        "Use UNKNOWN for an unestablished category and null for missing counts. "
        "Keep agenda items separate. Do not use outside knowledge.")
def evidence(task,condition,doc):
    rec=task['rec'] if condition!='blind' else '[withheld]'
    return (f"TARGET: {task['symbol']} | {task['date']} | {task['target']}\n"
        f"Pre-meeting proxy statement (DEF 14A) | Board recommendation: {rec}\n"
        +(f"Voting report (Form 8-K, Item 5.07) | {task['symbol']} | {task['date']}\n{doc}\n" if doc else '')
        +"Return winner, for_votes, against_votes and alert, in that order.")
SCHEMA={"type":"object","properties":{"winner":{"type":"string","enum":["FOR","AGAINST","UNKNOWN"]},
 "for_votes":{"type":["integer","null"]},"against_votes":{"type":["integer","null"]},
 "alert":{"type":"string","enum":["YES","NO","UNKNOWN"]}},"required":["winner","for_votes","against_votes","alert"],"additionalProperties":False}
def payload(msg):
    return dict(messages=[{"role":"system","content":SYSTEM},{"role":"user","content":msg}],
     seed=20261217,temperature=0.0,max_tokens=96,stream=False,
     response_format={"type":"json_schema","json_schema":{"name":"vote","strict":True,"schema":SCHEMA}})
def valid(s):
    if not isinstance(s,dict) or set(s)!=set(SCHEMA['required']):return False
    for key in ['winner','alert']:
        if s[key] not in SCHEMA['properties'][key]['enum']:return False
    for key in ['for_votes','against_votes']:
        if s[key] is not None and (type(s[key]) is not int or s[key]<0):return False
    return True
def stamp():return datetime.now(timezone.utc).isoformat()
def digest(x):return sha(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode())
@contextlib.contextmanager
def runtime(alias,log,parallel=1):
    config=PROV[alias]
    engine=Path(os.environ["LLAMA_SERVER"])
    model=Path(os.environ[config['env']])
    with model.open('rb') as f: h=hashlib.file_digest(f,'sha256').hexdigest()
    if h!=config['sha256']: raise ValueError(f'Model hash mismatch for {alias}')
    s=socket.socket()
    s.bind(('127.0.0.1',0));port=s.getsockname()[1];s.close()
    url=f'http://127.0.0.1:{port}'
    args=['--host','127.0.0.1','--port',str(port),'--no-webui','--jinja','--reasoning','off',
       '--no-context-shift','-ngl',os.environ.get('DSS_LAYERS','auto'),'-np',str(parallel),'-c','8192','-fa','on','--cache-ram','0',
       '-ctk','q8_0','-ctv','q8_0',
       '--seed','20261217','--alias',alias,'--threads','6','-m',str(model)]
    import secrets
    token=secrets.token_hex(24)
    args.extend(['--api-key',token])
    ses=requests.Session();ses.trust_env=False
    ses.headers.update({'Authorization':'Bearer '+token})
    with log.open('ab') as lf:
        proc=subprocess.Popen([str(engine),*args],stdin=subprocess.DEVNULL,stdout=lf,stderr=lf,
          creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        try:
            for i in range(180):
                if proc.poll() is not None:raise RuntimeError(f'Local runtime exited {proc.returncode}. See {log.name}')
                try:
                    if ses.get(url+'/health',timeout=2).status_code==200:break
                except requests.RequestException:pass
                time.sleep(0.5)
            else:raise TimeoutError('Model did not load')
            yield ses,url
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=10)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
            ses.close()
def execute(alias,items,out,parallel):
    logpath=out/(alias+'.jsonl')
    progress={r['call_id']:r for r in (lines(logpath) if logpath.exists() else [])}
    def mkkey(x):
        return digest([alias,PROV[alias]['sha256'],x['task'],x['condition'],payload(x['prompt'])])
    pending=[x for x in items if mkkey(x) not in progress]
    if not pending:
        print(alias,'cached',len(items),flush=True);return
    assert len({mkkey(x) for x in items})==len(items)
    print(stamp(),alias,'start',len(pending),'total',len(items),flush=True)
    with runtime(alias,out/(alias+'.log'),parallel) as (s,base),logpath.open('a',encoding='utf-8',newline='\n') as f:
        st=time.monotonic()
        def one(x):
            body=payload(x['prompt']);key=mkkey(x)
            for k in range(2):
                try:
                    resp=s.post(base+'/v1/chat/completions',json=body,timeout=(5,180))
                    if resp.status_code!=200:raise ValueError(resp.text[:400])
                    y=resp.json();answer=y['choices'][0]['message']['content'];break
                except Exception as e:
                    if k:raise
                    time.sleep(1)
            try: obj=json.loads(answer)
            except ValueError:obj=None
            return dict(model=alias,task=x['task'],condition=x['condition'],call_id=key,query_sha256=digest(body),
                        time_utc=stamp(),response=answer,parse_ok=valid(obj),finish=y['choices'][0]['finish_reason'],
                        usage=y['usage'],timings=y.get('timings',{}),**{k:obj.get(k) if valid(obj) else None for k in SCHEMA['required']})
        with concurrent.futures.ThreadPoolExecutor(max_workers=parallel) as ex:
            def batches():
                for j in range(0,len(pending),64):
                    yield from ex.map(one,pending[j:j+64])
            for i,r in enumerate(batches()):
                f.write(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n');f.flush()
                if i<2 or (i+1)%100==0 or i==len(pending)-1:
                    print(stamp(),alias,i+1,'/',len(pending),'elapsed',round(time.monotonic()-st,1),'tok',r['usage']['total_tokens'],'valid',r['parse_ok'],flush=True)
    print(alias,'done',flush=True)
if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('--inputs',type=Path,required=True);p.add_argument('--out',type=Path,default=D/'predictions')
    p.add_argument('--models',nargs='+',choices=list(PROV),default=['qwen','phi','llama'])
    p.add_argument('--parallel',type=int,default=1);args=p.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    items=lines(args.inputs)
    for model in args.models:execute(model,items,args.out,args.parallel)
