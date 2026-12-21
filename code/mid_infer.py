"""Run exactly the same full-passage task on the final issuer population."""
from generate import *
from extra import group
M=D/'mid'
def run():
    for lock in ['mid_lock','mid_cases_lock']:
        d=json.loads((D/'protocol'/(lock+'.json')).read_bytes())
        for p,h in d['files'].items():assert sha((D/p).read_bytes())==h,p
    xs=lines(M/'inputs.jsonl')
    for name in sys.argv[1:] or PROV:
        for slots,batch in group(xs):
            for j in range(3):
                try:
                    execute(name,batch,M,max(1,slots//2**j));break
                except Exception as err:
                    print(stamp(),str(err)[:160],flush=True)
                    if j==2:raise
        z=lines(M/(name+'.jsonl'))
        assert len(z)==len(xs)==len({r['call_id'] for r in z})
        print(stamp(),name,'final issuer group complete',len(z),flush=True)
if __name__=='__main__':run()
