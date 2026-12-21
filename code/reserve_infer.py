"""Issue the unaltered full-passage task on the reserve population."""
from extra import group
from generate import *
Z=D/'reserve'
def run():
    for lock in ['reserve_lock','reserve_cases_lock']:
        checks=json.loads((D/'protocol'/(lock+'.json')).read_bytes())
        for p,h in checks['files'].items():assert sha((D/p).read_bytes())==h,p
    inp=lines(Z/'inputs.jsonl')
    for alias in sys.argv[1:] or PROV:
        for slots,items in group(inp):
            for trial in range(3):
                try:
                    execute(alias,items,Z,max(1,slots//(2**trial)));break
                except Exception as err:
                    print(stamp(),str(err)[:210],flush=True)
                    if trial==2:raise
        z=lines(Z/(alias+'.jsonl'))
        assert len(z)==len(inp)==len({x['call_id'] for x in z})
        print(stamp(),alias,'reserve complete',len(z),flush=True)
if __name__=='__main__':run()
