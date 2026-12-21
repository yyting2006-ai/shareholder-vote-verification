"""Source tables for the review manuscript. All names here refer to fixed policies.
Confidence limits are descriptive, conditional on the logged predictions and original fits.
"""
from pathlib import Path
import json,sys
import numpy as np
import pandas as pd
from decisions import OUT as A,SCREENS,MODELS
from resample import draws,interval,mean_ci
D=A.parent
def measures(initial=False):
    x=pd.read_csv(A/'scored.csv',float_precision='round_trip')
    rows=[];comparisons=[]
    arms=x.query('condition in ["focus","full"]')
    for m,s in arms.groupby('model'):
        p=s.pivot(index='task',columns='condition',values=['right','exact','correct_alert','invalid'])
        f=s[s.condition.eq('full')].set_index('task').reindex(p.index)
        for label,select in [('all',f.split.notna()),('earlier',f.split.eq('earlier')),('later',f.split.eq('later')),('nonpilot',f.pilot.eq(0))]:
            t=p.loc[select];w=draws(f[select].symbol)
            for metric in ['right','exact','correct_alert','invalid']:
                for arm in ['full','focus','focus_minus_full']:
                    v=t[metric,arm] if arm!='focus_minus_full' else t[metric,'focus']-t[metric,'full']
                    val,lo,hi=mean_ci(v,w)
                    rows.append(dict(model=m,subset=label,arm=arm,metric=metric,n=len(t),total=int(v.sum()),value=val,lo=lo,hi=hi))
    for component,sample in [('','later'),('external_','external'),('reserve_','reserve'),('mid_','mid')]:
        if initial and component:continue
        tables=pd.read_csv(A/(component+'curves.csv'),float_precision='round_trip')
        z=pd.read_csv(A/(component+'portfolio.csv'))
        if sample=='later':z=z[z.era=='later']
        extent=pd.read_csv(A/(component+'loss_intervals.csv'),float_precision='round_trip')
        for m in MODELS:
            ctx=tables[tables.model.eq(m)]
            for pol in SCREENS:
                u=z[z.model.eq(m)&z.policy.eq(pol)].iloc[0]
                r=ctx[ctx.policy.eq(pol)&ctx.cap.eq(.10)].set_index('queue')
                assert np.isclose(100*(5*u.missed_silent+u.false_silent)/u.n,u.loss100)
                row=dict(split=sample,model=m,policy=pol,n=u.n,alerts=u.positives,empty=u.n-u.retained,miss=u.missed_silent,
                             false=u.false_silent,loss_0=u.loss100,slots=int(r.reviews.iloc[0]))
                for q in ['risk','empty','uniform','oracle']:
                    row['loss_'+q]=r.loc[q,'loss100']
                    if q=='risk':row.update(missed_review=r.loc[q,'missed'],false_review=r.loc[q,'false_alerts'])
                if pol not in ('always','never'):
                    for baseline in ['none','uniform','empty']:
                        a=extent[(extent.model==m)&(extent.lhs==pol+'.'+baseline)&(extent.rhs==pol+'.risk')].iloc[0]
                        assert np.isclose(a.value,row['loss_'+('0' if baseline=='none' else baseline)]-row['loss_risk'],atol=1e-6)
                        row.update({baseline+'_'+k:a[k] for k in ['value','lo','hi']})
                comparisons.append(row)
    pd.DataFrame(rows).to_csv(A/'field_rates.csv',index=False,float_format='%.14g')
    C=pd.DataFrame(comparisons);assert len(C)==(1 if initial else 4)*3*10
    C.to_csv(A/'loss_dashboard.csv',index=False,float_format='%.14g')
    for k in ['loose','anchor','always','never']:
        for s,block in C[C.policy.eq(k)].groupby('split'):
            assert all(block[b].nunique()==1 for b in ['loss_0','loss_risk','loss_uniform','loss_empty','loss_oracle']),(s,k)
    print(C.query('split=="later"')[['model','policy','miss','false','loss_0','loss_risk','loss_empty','loss_uniform','loss_oracle']].round(2).to_string(index=False))
def cross_model():
    # Comparable operating alternatives on the three pay-only sets.
    comparison=pd.read_csv(A/'loss_dashboard.csv')
    rates=pd.read_csv(A/'given_exact.csv').query('kind=="ALL"')
    inputs=pd.read_csv(A/'set_curves.csv').query('cap==.10 and cut==.30')
    new=[]
    for label in ['later','external','reserve','mid']:
        c=comparison[comparison.split.eq(label)]
        for m in MODELS:
            u=c[c.model==m].set_index('policy')
            g=rates[rates.cohort.eq(label)&rates.model.eq(m)].iloc[0]
            row=dict(split=label,model=m,n=g.n,exact=g.exact,wrong_explicit_given_exact=g.wrong_explicit_given_exact,
                   missing_given_exact=g.missing_given_exact)
            for k in ['direct','reported','loose','union']:
                row[k+'_loss']=u.loc[k,'loss_0']
                row[k+'_risk']=u.loc[k,'loss_risk']
            new.append(row)
    z=pd.DataFrame(new)
    z.to_csv(A/'transfer_dashboard.csv',index=False,float_format='%.12g')
    print(z.round(2).to_string(index=False))
    # Hold proposal type fixed for the manuscript's issuer comparison. Include
    # just the 172 pay items for the later period. Use 375 in the main table.
    panel=pd.read_csv(A/'portfolio.csv').query('era=="later_PAY"')
    assert panel.n.unique().tolist()==[172]
    pay=panel.pivot(index='model',columns='policy',values='loss100')
    first=[pay.loc[m,mode] for m in MODELS for mode in ['direct','reported']]
    assert pay.loose.nunique()==1
    first.append(float(pay.loose.iloc[0]))
    entries=['Later & '+' & '.join(f'{v:.2f}'for v in first)+r' \\']
    for cohort,label in [('external','Outside'),('reserve','Reserve'),('mid','Mid-cap')]:
        section=z[z.split.eq(cohort)].set_index('model')
        assert len(section)==3 and section.loose_loss.nunique()==1
        scores=[section.loc[m,f]for m in MODELS for f in ['direct_loss','reported_loss']]
        scores.append(float(section.loose_loss.iloc[0]))
        entries.append(label+' & '+' & '.join(f'{v:.2f}'for v in scores)+r' \\')
    (D/'manuscript').mkdir(exist_ok=True)
    (D/'manuscript/transfer_rows.tex').write_text('\\newcommand{\\TransferRows}{%\n'+'\n'.join(entries)+'\n}\n',encoding='utf-8')
def table():
    c=pd.read_csv(A/'loss_dashboard.csv')
    s=c[c.split.eq('later')].set_index(['model','policy'])
    t=[]
    for k,label in [('direct','Direct decision'),('reported','Recount'),('literal','Pair in text'),('agreed','Header agreement'),
                    ('rescue','Header first'),('union','Unique pair first')]:
        t.append(label+' & '+' & '.join(f'{s.loc[(m,k),col]:.2f}' for m in MODELS for col in ['loss_0','loss_risk'])+r' \\')
    (D/'manuscript').mkdir(exist_ok=True)
    (D/'manuscript/model_rows.tex').write_text('\\newcommand{\\ModelRows}{%\n'+'\n'.join(t)+'\n}\n',encoding='utf-8')
if __name__=='__main__':
    measures('--initial' in sys.argv)
    if '--initial' not in sys.argv:cross_model()
    table()
