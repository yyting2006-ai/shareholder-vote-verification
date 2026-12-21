"""Supplementary policy comparisons. Fit only to earlier examples via decisions.py."""
from decisions import *
from sklearn.metrics import brier_score_loss,log_loss,roc_auc_score
from gaps import price
from resample import interval,draws

def comparable(x,policy,ph,lam=5.):
    d=x[policy].to_numpy(dtype=float)
    empty=np.isnan(d)
    low=(ph>1/(1+lam)).astype(int)
    orig=np.nan_to_num(d,copy=True,nan=0).astype(int)
    for strategy,a in [('silent',orig),('precautionary',np.where(empty,1,orig)),
                       ('missing_only',np.where(empty,low,orig)),('all_posteriors',low)]:
        y=x.target.to_numpy()
        fn=(1-a)*y;fp=a*(1-y)
        risks=np.where(a==1,1-ph,lam*ph)
        acts=fn*lam+fp
        for limit in [0,.05,.1,.2,.5,1.]:
            n=len(x);k=int(np.floor(n*limit+1e-10));m=int(empty.sum())
            for priority in ['risk','risk_stop','gaps_stop','gaps_uniform','empty','uniform','oracle']:
                pr=risks
                if priority in ['gaps_stop','empty']:pr=empty.astype(float)
                if priority in ['uniform','gaps_uniform']:pr=np.zeros(n)
                if priority=='oracle':pr=acts
                nk=min(k,m) if 'gaps' in priority else min(k,int((risks>.1).sum())) if priority=='risk_stop' else k
                w=weights(pr,nk)
                assert np.isclose(w.sum(),nk) and max(w)<=1.000001 and w.min()>=0
                stats=(fn@w,fp@w,(a*y)@w,((1-a)*(1-y))@w,fn.sum(),fp.sum())
                for q,h in [(1.,0),(.9,.01),(.9,.05)]:
                    if (strategy!='silent' or limit!=.1) and q!=1:continue
                    r=price(n,stats,lam,5,WAGE,q,h,nk)
                    yield dict(strategy=strategy,queue=priority,cap=limit,n=n,empty=m,changed=int((orig!=a).sum()),ratio=lam,success=q,harm=h,**r)
def run():
    out=[];state=[];calibr=[];precision=[];mismatch=[]
    for cohort,file in [('later','policy_inputs'),('external','external_scored'),('reserve','reserve_scored'),('mid','mid_scored')]:
        xx=pd.read_csv(OUT/(file+'.csv'),float_precision='round_trip')
        for alias,x in xx.groupby('model'):
            assert not x.duplicated('task').any()
            for key,ph in [('rules',x.p_rules.to_numpy()),('hybrid',x.p_all.to_numpy())]:
                y=x.target.to_numpy()
                state.append(dict(cohort=cohort,model=alias,source=key,n=len(x),positives=y.sum(),mean_p=ph.mean(),auc=roc_auc_score(y,ph),
                       brier=brier_score_loss(y,ph),log_loss=log_loss(y,ph),baseline_brier=np.mean((y-155/684)**2)))
                edges=np.array([0,.01,.02,.05,.1,.2,.3,.5,.75,.9,.95,1.])
                for a,b in zip(edges,edges[1:]):
                    inc=(ph>=a)&(ph<b)
                    if inc.any():calibr.append(dict(cohort=cohort,model=alias,source=key,low=a,high=b,n=inc.sum(),mean_p=ph[inc].mean(),observed=y[inc].mean()))
            for p in SCREENS:
                rule=p in ('anchor','loose','always','never')
                probability=(x.p_rules if rule else x.p_all).to_numpy()
                for r in comparable(x,p,probability):
                    out.append(dict(cohort=cohort,model=alias,policy=p,**r))
            truth=x.true_F.to_numpy(),x.true_A.to_numpy()
            def exact(a,b):
                return (a==truth[0])&(b==truth[1])
            exact0=exact(x.for_votes,x.against_votes)
            assert np.all(x.exact==exact0.astype(int))
            def pairs_for(p):
                if p in ('reported','literal','agreed'):
                    a,b=x.for_votes,x.against_votes
                else:
                    k='loose' if p in ('loose','union') else 'anchor'
                    a,b=x[k+'_F'],x[k+'_A']
                    if p in ('union','rescue'):a,b=a.fillna(x.for_votes),b.fillna(x.against_votes)
                return exact(a,b)&x[p].notna()
            for p in ('reported','literal','agreed','anchor','loose','union','rescue'):
                ok=pairs_for(p);m=x[p].notna();err=(x[p]!=x.target)&m
                precision.append(dict(cohort=cohort,model=alias,policy=p,n=len(x),retained=int(m.sum()),exact=int(ok.sum()),
                    retained_accuracy=ok.sum()/max(m.sum(),1),blank=int((~m).sum()),true_blank=int(((~m)&(x.target==1)).sum()),
                    wrong_pair_correct_alert=int((~ok&m&~err).sum()),incorrect_alert=int(err.sum()),
                    alert_accuracy_among_answers=(m.sum()-err.sum())/max(m.sum(),1),
                    discard_exact=int((~m&exact0).sum()),added_exact=int((ok&~exact0).sum())))
            for kind,group in [('ALL',x),*list(x.groupby('kind'))]:
                w=draws(group.symbol)
                a=group.direct.fillna(0).astype(int).to_numpy()
                b=group.reported.fillna(0).astype(int).to_numpy()
                exact=group.exact.eq(1).to_numpy()
                target=group.target.to_numpy()
                assert np.all(b[exact]==target[exact])
                valid=group.direct.notna().to_numpy()
                vec=exact&(a!=target)
                m=w@exact.astype(int)
                ci=interval((w@vec.astype(int))/np.where(m>0,m,np.nan))
                mismatch.append(dict(cohort=cohort,model=alias,kind=kind,n=len(group),exact=exact.sum(),
                   missing_given_exact=(exact&~valid).sum(),wrong_explicit_given_exact=(vec&valid).sum(),errors_if_silent=vec.sum(),
                   proportion=vec.sum()/max(exact.sum(),1),lo=ci[0],hi=ci[1],
                   fn=(vec&(target==1)).sum(),fp=(vec&(target==0)).sum()))
    for name,x in [('pricing',out),('model_calibration',state),('calibration_bins',calibr),('exact_summary',precision),('given_exact',mismatch)]:
        pd.DataFrame(x).to_csv(OUT/(name+'.csv'),index=False,float_format='%.12g')
    z=pd.DataFrame(out)
    for cohort,filename in [('later','curves'),('external','external_curves'),('reserve','reserve_curves'),('mid','mid_curves')]:
        ref=pd.read_csv(OUT/(filename+'.csv'))
        base=z[(z.cohort==cohort)&(z.strategy=='silent')&(z.success==1)]
        joint=ref.merge(base,on=['model','policy','queue','cap'],suffixes=('_main','_extra'),validate='one_to_one')
        assert len(joint)==3*10*4*6
        assert np.allclose(joint.loss100_main,joint.loss100_extra)
        print('joint check',cohort,len(joint),'agreement')
if __name__=='__main__':run()
