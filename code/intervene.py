"""Governance counterfactual and repeat experiment. Requests use the frozen response interface."""
from generate import *
B=D/'intervention';B.mkdir(exist_ok=True)
DATA=D/'data'
def prep():
    t=lines(DATA/'items.jsonl')
    selected=set(sorted((x['task'] for x in t),key=lambda k:sha(('repeat-v1|'+k).encode()))[:212])
    ix={z['task']:z for z in t}
    xs=[]
    for row in lines(DATA/'inputs.jsonl'):
        a=row['condition'];uid=row['task'];msg=row['prompt']
        if a not in ('full','focus'):continue
        rec=ix[uid]['rec'];alt='FOR' if rec=='AGAINST' else 'AGAINST'
        header='Pre-meeting proxy statement (DEF 14A) | Board recommendation: '
        assert msg.count(header+rec)==1
        new=msg.replace(header+rec,header+alt,1)
        assert new.split('\n')[0]==msg.split('\n')[0] and new.split('\n')[2:]==msg.split('\n')[2:]
        xs.append(dict(task=uid,condition=a+'_flip',prompt=new))
        if uid in selected:xs.append(dict(task=uid,condition=a+'_repeat',prompt=msg))
    save(B/'inputs.jsonl',xs)
    assert len(xs)==2542
    (B/'repeat_ids.txt').write_text('\n'.join(sorted(selected))+'\n',encoding='utf-8')
    print(collections.Counter(x['condition'] for x in xs))
def run():
    locks=json.loads((D/'protocol/flip_lock.json').read_bytes())
    for p,h in locks['files'].items():assert sha((D/p).read_bytes())==h,p
    items=lines(B/'inputs.jsonl')
    def slots(r):
        if r['condition'].startswith('focus'):return 8
        return 2 if len(r['prompt'])<=5800 else 1
    for alias in sys.argv[1:] or list(PROV):
        for np in [8,2,1]:
            rows=[x for x in items if slots(x)==np]
            for attempt in range(3):
                try:execute(alias,rows,B,max(1,np//2**attempt));break
                except Exception as e:
                    print(stamp(),e,flush=True)
                    if attempt==2:raise
        z=lines(B/(alias+'.jsonl'))
        assert len(z)==len(items)==len({r['call_id'] for r in z})
        print(alias,'finished',len(z),flush=True)
if __name__=='__main__':
    if '--prepare' in sys.argv:prep()
    else:run()
