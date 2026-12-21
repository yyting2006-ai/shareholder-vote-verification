"""Run the three local checkpoints, one at a time. Restart safely on partial batches."""
from generate import *
def campaign():
    out=D/'predictions';out.mkdir(exist_ok=True)
    cfg=json.loads((D/'protocol/locked.json').read_text('utf-8'))
    for name,hash0 in cfg['files'].items():
        if sha((D/name).read_bytes())!=hash0:raise ValueError(f'Mismatch {name}')
    items=lines(D/'data/inputs.jsonl')
    short=[x for x in items if x['condition']!='full']
    main=[x for x in items if x['condition']=='full' and len(x['prompt'])<=5800]
    long=[x for x in items if x['condition']=='full' and len(x['prompt'])>5800]
    assert len(short)+len(main)+len(long)==len(items)
    for name in sys.argv[1:] or ['qwen','phi','llama']:
        for segment,inp,slots in [('short',short,8),('main',main,2),('long',long,1)]:
            print(name,segment,'n',len(inp),'slots',slots,flush=True)
            for attempt in range(3):
                try:
                    execute(name,inp,out,slots)
                    break
                except Exception as e:
                    print(stamp(),str(e)[:240],flush=True)
                    if attempt==2:raise
                    slots=max(1,slots//2)
        a=lines(out/(name+'.jsonl'))
        assert len(a)==len(items)==len({r['call_id'] for r in a})
        assert {(r['task'],r['condition']) for r in a}=={(r['task'],r['condition']) for r in items}
        print(stamp(),name,'complete',sum(r['parse_ok'] for r in a),'parsed',flush=True)
if __name__=='__main__':campaign()
