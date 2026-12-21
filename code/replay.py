"""Recalculate the analyses and figures from released item records and local response logs.
This script does not contact any online service, run a language model, or read personal data.
It writes under analysis, manuscript/figures, figures_editable, qa/figures and tools.
Use a fresh copy to preserve any saved reference outputs. Run with Python assertions enabled.
"""
import argparse,os,sys
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_MAX_THREADS']:
    os.environ[k]='1'
if not __debug__:raise RuntimeError('Please enable verification by omitting the -O flag.')
import json,time
from pathlib import Path
from filings import D,DATA,sha
import numpy as np
import pandas as pd
import evaluate,offline
from evaluate import MODELS,A
def check_files(from_text=False):
    matched=set();unavailable=set()
    sources={'data/evidence.json','data/inputs.jsonl','sensitivity/inputs.jsonl','intervention/inputs.jsonl'}
    sources|={s+'/'+p for s in ('mid','external','reserve') for p in ('inputs.jsonl','evidence.json')}
    for f in sorted((D/'protocol').glob('*lock*.json')):
        for name,h in json.loads(f.read_bytes())['files'].items():
            if not (D/name).exists():
                if name=='funds/review.csv' or (not from_text and name in sources):
                    unavailable.add(name)
                    continue
                raise FileNotFoundError(name)
            assert sha((D/name).read_bytes())==h,name
            matched.add(name)
    print(len(matched),'locked files matched.',len(unavailable),'text-side inputs separated from this copy.',flush=True)
def rules(from_text):
    import rule_only,gaps,action_replay,resolution,operations,planner,lineage,attribution
    check_files(from_text)
    lineage.run()
    rule_only.run(offline=not from_text)
    original=gaps.load
    try:
        if not from_text:gaps.load=offline.inventory
        gaps.main()
    finally:gaps.load=original
    resolution.results(resolution.score(False),False)
    s=action_replay.population(True)
    s.to_csv(A/'set_items.csv',index=False,float_format='%.14g')
    action_replay.summarize(s)
    operations.run()
    import review_bounds
    review_bounds.run()
    attribution.run()
    planner.build()
def institutions():
    import funds_score,followup,archive,use,units
    funds_score.table()
    followup.analyze()
    use.watchlist()
    use.remove_funds()
    units.run()
    archive.compute()
def model(from_text):
    import decisions,resample,features
    check_files(from_text)
    features.validate()
    offline.score(from_text=from_text)
    decisions.run(pd.read_csv(A/'filings.csv'))
    resample.performance(pd.read_csv(A/'scored.csv'))
    resample.risk_intervals(pd.read_csv(A/'policy_inputs.csv'))
def extensions(from_text):
    import evaluate_more,pricing,counter,resolution,resources,diagnostics,reporting,transfer_audit,targeted
    for s in ['external','reserve','mid']:
        print('Additional cohort',s,flush=True)
        evaluate_more.ext(MODELS,D/s,s,offline=not from_text)
    evaluate_more.alternate_score(MODELS,offline=not from_text)
    counter.analyze(MODELS,offline=not from_text)
    resolution.results(resolution.score(True),True)
    pricing.run()
    resources.run()
    diagnostics.probe();diagnostics.flip_tabs();diagnostics.triage_counts()
    reporting.measures();reporting.cross_model();reporting.table()
    transfer_audit.run()
    targeted.run()
def main(args):
    t=time.perf_counter()
    run=lambda a:args.part=='all' or a==args.part
    if run('rules'):rules(args.from_text)
    if run('institutions'):institutions()
    if run('models'):model(args.from_text)
    if run('extensions'):extensions(args.from_text)
    if run('revision'):
        import review_pool,review_refit
        review_pool.run(10000)
        review_refit.run(10000,args.jobs)
    if run('figures') and not args.no_figures:
        import plots,summary_plot,study_tables
        plots.figures(range(1,9))
        summary_plot.graphical()
        study_tables.table()
    print('Completed',args.part,'in',round(time.perf_counter()-t,1),'seconds.',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--part',choices=('all','rules','institutions','models','extensions','revision','figures'),default='all')
    p.add_argument('--from-text',action='store_true',help='Use reconstructed local prompts and filing passages for model scoring.')
    p.add_argument('--no-figures',action='store_true')
    p.add_argument('--jobs',type=int,default=1,help='parallel workers for the three review refits (1 to 3)')
    main(p.parse_args())
