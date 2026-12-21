"""Checks independent of original text, model downloads and the timing exercise.
Run python -m unittest discover -s tests -p test_replay.py after replay.py.
"""
from pathlib import Path
from itertools import product,combinations
from fractions import Fraction
import unittest,sys,math,json
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'code'))
from filings import D,DATA,sha,records,lines
from action_set import decision
from features import views,check,reqmap,PROV,SOURCES
from replay import check_files
from decisions import weights
A=D/'analysis'
class Reproduction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g=[pd.read_csv(D/k/'items.csv') for k in ['data','external','reserve','mid']]
        cls.all=pd.concat(cls.g,ignore_index=True)
        cls.r=pd.read_csv(A/'set_items.csv')
    def test_targeted(self):
        c=pd.read_csv(A/'targeted_calls.csv')
        x=pd.read_csv(A/'targeted_items.csv')
        self.assertEqual(len(x),3954)
        self.assertEqual(c.shape[0],84)
        y=self.r.query('cut==0.30 and split!="earlier" and policy=="set"').set_index('task')
        masks=x.task.map(y.action).ne(0)
        self.assertTrue((masks==x.blank_or_alert).all())
        for row in c.itertuples():
            u=x[(x.kind==row.kind)&(x.model==row.model)]
            if row.sample!='pooled':u=u[u.cohort==row.sample]
            q={'none':u.task.isna(),'all':u.task.notna(),'gaps':u.unresolved.eq(1),
               'gaps_alerts':masks.loc[u.index]}[row.route]
            a=u.rule.where(~q,u.recount)
            self.assertEqual(len(u),row.n)
            self.assertEqual((int(q.sum()),int(u.loc[q].total_tokens.sum())),(row.requests,row.tokens))
            self.assertEqual((sum(u.truth>a),sum(a>u.truth)),(row.miss,row.false_alarm))
        q=c.query('kind=="PAY" and model=="qwen" and sample=="pooled"').set_index('route')
        self.assertEqual(q.requests.tolist(),[0,41,88,1115])
        self.assertEqual(q.tokens.tolist(),[0,50427,109571,1355380])
        self.assertEqual(q.loss.tolist(),[36,1,0,0])
        self.assertAlmostEqual(q.loc['gaps_alerts','break_even_per_added_call'],1./47)
    def test_commitments(self):
        check_files()
        self.assertEqual(sum(map(len,reqmap().values())),11780)
        self.assertEqual(set(views()),set(self.all.task))
        for x in self.g:
            self.assertTrue(x['task'].is_unique)
        for a,b in combinations(self.g,2):
            self.assertTrue(set(a.cik).isdisjoint(b.cik))
            self.assertTrue(set(a.symbol).isdisjoint(b.symbol))
    def test_population(self):
        a=self.all
        self.assertEqual((len(a),a.task.nunique(),a.meeting.nunique(),a.symbol.nunique()),(2002,2002,1369,855))
        self.assertEqual((a.kind=='SH').sum(),651)
        self.assertEqual(a.alert.sum(),238)
        self.assertTrue((a.proxy_date.lt(a.date)&a.date.le(a.vote_date)).all())
        self.assertTrue((a.date<='2026-12-15').all())
        self.assertEqual(int((a.dissent>.5).sum()),39)
        self.assertTrue(np.array_equal(a.alert,(np.where(a.rec=='FOR',a.A,a.F)*10>3*(a.F+a.A)).astype(int)))
        self.assertTrue((a.winner==np.where(a.F>a.A,'FOR','AGAINST')).all())
        self.assertTrue((a.loc[a.pilot.eq(1),'split']=='earlier').all())
        self.assertEqual(a[a.pilot.eq(1)].shape[0],3)
        self.assertTrue(a.groupby('cik').symbol.nunique().eq(1).all())
        self.assertEqual(len(records(DATA/'fetch.csv')),2746)
        self.assertEqual(len(set(x['file'] for x in records(DATA/'fetch.csv'))),2746)
    def test_possible_decisions(self):
        pairs=[(9,1),(7,3),(6,4),(3,7),(1,9)]
        for rec,cut,num in product(['FOR','AGAINST'],[.2,.3,.4,.5],range(6)):
            for group in combinations(pairs,num):
                opinions={int(Fraction(v[rec=='FOR'],sum(v))>Fraction(str(cut))) for v in group}
                a,p,status=decision(group,rec,cut)
                self.assertEqual(a, next(iter(opinions)) if len(opinions)==1 else None)
                self.assertEqual(p,group[0] if num==1 else None)
                self.assertEqual(status,'none' if not num else 'single' if num==1 else 'conflict' if len(opinions)>1 else 'invariant')
        self.assertEqual(decision([(70,30),(70,30)],'FOR'),(0,(70,30),'single'))
        self.assertEqual(decision([(70,30),(69,31)],'FOR')[2],'conflict')
    def test_empirical_sets(self):
        df=self.r
        self.assertEqual(len(df),2002*12)
        self.assertFalse(df.duplicated(['task','cut','policy']).any())
        for (sp,c),s in df.groupby(['split','cut']):
            a=s[s.policy=='set'].set_index('task');b=s[s.policy=='unique'].set_index('task')
            self.assertTrue(a.loc[a.includes_truth.eq(1),'wrong_action'].eq(0).all())
            self.assertEqual(int(b.unresolved.sum()-a.unresolved.sum()),(a.state=='invariant').sum())
            self.assertTrue((a.emitted==a.candidate_n.eq(1)).all())
            self.assertTrue((a.action.isna()==a.state.isin(['conflict','none'])).all())
            self.assertTrue((a.loc[a.state=='conflict','bound_low']<=c).all())
            self.assertTrue((a.loc[a.state=='conflict','bound_high']>c).all())
        final=df.query("split=='mid' and cut==.3 and policy=='set'")
        self.assertEqual(final.state.value_counts().to_dict(),dict(single=312,invariant=49,conflict=5,none=11))
        self.assertEqual([int(final[i].sum()) for i in ('includes_truth','wrong_pair','fn','fp')],[362,4,3,1])
        self.assertEqual(final[final.fp==1].symbol.tolist(),['UGI'])
        self.assertEqual(final[final.symbol=='NYT'].A.iloc[0],0)
    def test_queues(self):
        # Independently integrate all discrete priorities in the reported curves.
        curves=pd.read_csv(A/'set_curves.csv')
        self.assertEqual(len(curves),540)
        maps={k:v for k,v in self.r.groupby(['split','cut','policy'])}
        for p in curves.itertuples():
            u=maps[p.split,p.cut,p.policy]
            room=math.floor(len(u)*p.cap+1e-10);used=0;weighted=0
            for rank in [2,1,0]:
                b=u.loc[u.priority==rank]
                k=min(room,len(b)) if rank else 0
                if len(b):weighted+=(5*b.fn.sum()+b.fp.sum())*(1-k/len(b))
                room-=k;used+=k
            self.assertEqual(p.examined,used)
            self.assertAlmostEqual(p.loss100,100*(weighted+used*.1)/len(u))
            self.assertAlmostEqual(p.wage5,49.40*used*5/60)
        self.assertAlmostEqual(100*(1+.1*16)/377,curves.query('split=="mid" and cap==.1 and cut==.3 and policy=="set"').loss100.iloc[0])
    def test_accounting(self):
        r=pd.read_csv(A/'review_path.csv')
        v=pd.read_csv(A/'review_components.csv')
        self.assertEqual(len(r),5*9*5)
        # Compute the counterfactual with a different implementation using fractional weights.
        z=self.r.query('cut==.30')
        for (s,c),t in r.groupby(['split','cap']):
            x=z.query('split==@s and policy=="unique"')
            maximum=math.floor(len(x)*c+1.e-10)
            ranks=x.state.map({'single':0,'invariant':1,'none':2,'conflict':3}).values
            a=t.set_index('path')
            for key,rank0,eligible in [('uniform',x.unresolved.values,ranks>0),
                                       ('priority',ranks,ranks>0),('stop',ranks,ranks>1),
                                       ('matched_volume',x.unresolved.values,ranks>1)]:
                used=min(maximum,eligible.sum())
                paid=weights(rank0,used)
                self.assertEqual(a.loc[key,'reviews'],used)
                self.assertAlmostEqual(a.loc[key,'loss100'],100*((5*x.fn+x.fp)@(1-paid)+.1*used)/len(x))
            y=v[(v.split==s)&(v.cap==c)].set_index('effect')
            self.assertAlmostEqual(y.loc['combined','gain100'],sum(y.loc[k,'gain100'] for k in ['prioritize','stop_early','release_decision']))
        np.testing.assert_allclose(v.gain100,v.decision100+v.review100,atol=1.e-10)
        mid=r.query('split=="mid" and cap==.10').set_index('path')
        self.assertAlmostEqual(mid.loc['matched_volume','expected_fn'],3*49/65)
        self.assertAlmostEqual(mid.loc['priority','loss100'],100*4.7/377)
    def test_priority_lottery(self):
        p=np.array([2,3,3,2,0,1,0,0.])
        for k in range(len(p)+1):
            plans=list(combinations(range(len(p)),k))
            best=max(sum(p[j] for j in x) for x in plans)
            winners=np.array([[int(j in x) for j in range(len(p))] for x in plans if sum(p[j] for j in x)==best])
            np.testing.assert_allclose(weights(p,k),winners.mean(axis=0))
    def test_governance(self):
        f=pd.read_csv(A/'fund_records.csv')
        self.assertEqual([len(f),f.linked.sum(),f.agrees.sum(),f.mismatch.sum()],[1593,1562,1550,0])
        self.assertEqual(f.task.nunique(),531)
        t=pd.read_csv(A/'fund_unit_directions.csv')
        self.assertEqual(t.changed_direction.sum(),0)
        u=pd.read_csv(A/'fund_unit_items.csv').query('unit_filter==1 and variant=="all_rows"')
        self.assertEqual([len(u),u.residual_flag.sum(),u.any_opposition.sum(),(u.residual_flag*u.any_opposition).sum()],[349,39,14,11])
        ws=pd.read_csv(A/'watchlist_assignments.csv')
        r=pd.read_csv(A/'watchlist.csv').query('capacity==.10 and cut==.3').set_index('policy')
        for k,v in ws.groupby('policy'):
            self.assertAlmostEqual(v.selection_probability.sum(),29)
            self.assertEqual(len(v),306)
            self.assertTrue(v.task.is_unique)
            self.assertTrue((v.selection_probability>=0).all() and (v.selection_probability<=1).all())
            self.assertAlmostEqual(v.subsequent@v.selection_probability,r.loc[k,'expected'])
        self.assertEqual(r.loc['set_checked','checks'],4)
        self.assertEqual(r.loc['unique_checked','checks'],25)
    def test_all_model_records(self):
        data=pd.read_csv(A/'all_requests.csv');self.assertEqual(data.requests.sum(),35340)
        for r in data.itertuples():
            f=D/r.sample/(r.model+'.jsonl')
            self.assertEqual(sha(f.read_bytes()),r.sha256)
            self.assertEqual(len(check(r.sample,r.model)),r.requests)
        self.assertEqual(len(data),len(PROV)*len(SOURCES))
        self.assertEqual(set(data.model),set(PROV))
        for m in PROV:
            self.assertEqual(data[data.model==m].requests.sum(),11780)
    def test_primary_totals(self):
        s=pd.read_csv(A/'performance_all.csv').set_index(['model','condition']).sort_index()
        op=pd.read_csv(A/'performance_opposite.csv')
        self.assertTrue((op.counters*op.denominator==op.opposed_total).all())
        g=op.groupby(['model','condition']).sum().sort_index()
        self.assertTrue(g.index.equals(s.index))
        for k in ['denominator','explicit','right','exact','correct_alert','donor_pair','invalid']:
            self.assertTrue(g[k].equals(s[k]))
        data=pd.read_csv(A/'scored.csv')
        self.assertEqual(len(data),18429)
        for m,a in data.groupby('model'):
            for c,v in a.groupby('condition'):
                r=s.loc[(m,c)]
                self.assertEqual(r.denominator,len(v))
                self.assertEqual(r.exact,((v.true_F==v.for_votes)&(v.true_A==v.against_votes)).sum())
                self.assertEqual(r.correct_alert,((v.alert=='YES')&v.truth_alert.eq(1)|(v.alert=='NO')&v.truth_alert.eq(0)).sum())
            v=a[a.condition.isin(['advice','flipped'])]
            self.assertEqual(len(v),2118)
            self.assertTrue(v.winner.isin(['FOR','AGAINST']).all())
            self.assertTrue(((v.winner==v.rec)==(v.condition=='advice')).all())
        ext=pd.read_csv(A/'external_scored.csv').query('model=="qwen"')
        self.assertEqual((ext.exact.sum(),len(ext)),(190,190))
        self.assertEqual((ext.direct.eq(0)&ext.truth_alert.eq(1)).sum(),6)
        self.assertEqual((ext.direct.eq(1)&ext.truth_alert.eq(0)).sum(),2)
    def test_loss_and_selection(self):
        for label in ['','external_','reserve_','mid_']:
            a=pd.read_csv(A/(label+'portfolio.csv'))
            a=a[a.retained>0]
            np.testing.assert_allclose(a.observed-a.true_fraction,a.selection+a.classification,atol=1e-9)
            np.testing.assert_allclose(a.loss100,(5*a.missed_silent+a.false_silent)*100/a.n,atol=1e-8)
            b=pd.read_csv(A/(label+'curves.csv'))
            np.testing.assert_allclose(b.loss100,(5*b.missed+b.false_alerts+.1*b.reviews)*100/b.n,atol=1e-8)
            self.assertTrue((b.reviews==np.floor(b.cap*b.n+1e-10)).all())
            p=b[b.queue=='oracle']
            for label,sub in b.groupby('queue'):
                q=sub.merge(p,on=['model','policy','cap'],suffixes=['','_best'])
                self.assertTrue((q.loss100>=q.loss100_best-1e-9).all())
    def test_proposal_type(self):
        out=pd.read_csv(A/'proposal_type_transfer.csv').query('threshold==.3')
        items=pd.read_csv(A/'proposal_type_items.csv').query('threshold==.3')
        self.assertEqual(len(out),6);self.assertEqual(len(items),3*1318)
        self.assertFalse(items.duplicated(['task','model']).any())
        self.assertTrue(items.cohort.ne('earlier').all())
        self.assertEqual(set(items.task),set(self.all[self.all.split!='earlier'].task))
        for r in out.itertuples():
            g=items[(items.model==r.model)&(items.kind==r.kind)]
            self.assertEqual((len(g),g.truth.sum(),g.exact.sum()),(r.n,r.positives,r.exact))
            for mode in ['direct','recount']:
                miss=(g[mode].eq(0)&g.truth.eq(1)).sum()
                false=(g[mode].eq(1)&g.truth.eq(0)).sum()
                self.assertEqual((miss,false),(getattr(r,mode+'_miss'),getattr(r,mode+'_false')))
                self.assertAlmostEqual(100*(5*miss+false)/len(g),getattr(r,mode+'_loss100'))
            self.assertAlmostEqual(r.direct_loss100-r.recount_loss100,r.gain)
        p=out.query('model=="qwen" and kind=="PAY"').iloc[0]
        self.assertEqual([p.n,p.issuers,p.positives,p.exact,p.pairs,p.direct_miss,p.direct_false,p.recount_loss100],
                         [1115,852,53,1106,1115,40,12,0])
        s=out.query('model=="qwen" and kind=="SH"').iloc[0]
        self.assertEqual([s.n,s.exact,s.recount_miss,s.recount_false],[203,111,1,41])
    def test_vote_consensus(self):
        r=pd.read_csv(A/'resolution_items.csv').query('policy=="quorum"').set_index('task')
        p=pd.concat([pd.read_csv(A/f)for f in ['filings.csv','external_scored.csv','reserve_scored.csv']],ignore_index=True)
        values={uid:list(zip(g.for_votes,g.against_votes)) for uid,g in p.groupby('task')}
        self.assertEqual(len(r),len(values))
        for case in lines(DATA/'candidate_pairs.jsonl'):
            uid=case['task']; pool={(a,b)for a,b,_ in case['candidates']}
            chosen=pool if len(pool)<=1 else {k for k in pool if values[uid].count(k)>=2}
            self.assertLessEqual(len(chosen),1)
            self.assertEqual(bool(chosen),bool(r.loc[uid,'found']))
            if chosen:self.assertIn((r.loc[uid,'f'],r.loc[uid,'a']),chosen)
        x=r.query('split=="reserve" and n_candidates>1')
        self.assertEqual((len(x),x.exact.sum(),x.found.sum(),x.fn.sum(),x.fp.sum()),(40,32,32,0,0))
        self.assertEqual(x[x.symbol.eq('CB')].found.sum(),0)
    def test_interventions(self):
        x=pd.read_csv(A/'counterfactual_items.csv')
        self.assertEqual(len(x),3*2542)
        self.assertTrue((x.correct_counts<=x.alert_pair_recount).all())
        self.assertTrue(x.loc[x.condition=='repeat','need_switch'].eq(0).all())
        self.assertFalse(x.duplicated(['model','task','arm','condition']).any())
        p=pd.read_csv(A/'paired_repeat.csv')
        self.assertEqual(len(p),30)
        for row in p.query('metric=="changed_known"').itertuples():
            v=x[(x.model==row.model)&(x.arm==row.arm)]
            a=v[v.condition=='repeat'].set_index('task')
            b=v[v.condition=='flip'].set_index('task').loc[a.index]
            self.assertEqual(row.n,len(a))
            self.assertEqual((row.repeat,row.flip,row.both),(a.changed_known.sum(),b.changed_known.sum(),(a.changed_known&b.changed_known).sum()))
            self.assertAlmostEqual(row.difference,(row.flip-row.repeat)/row.n)
        y=pd.read_csv(A/'probe_items.csv')
        self.assertEqual(len(y),3375)
        self.assertTrue((y.correct+y.wrong+y.unknown==1).all())
        self.assertTrue((y.miss+y.false==y.wrong).all())
        gold=self.all.set_index('task').alert
        self.assertTrue((y.truth==y.task.map(gold)).all())
        self.assertTrue((y.correct==y.alert.eq(y.truth)).all())
        q=y.groupby(['model','condition']).correct.sum().unstack()
        self.assertEqual(q.loc[['qwen','phi','llama'],['raw','opposition','percent']].values.tolist(),
                         [[181,100,375],[48,60,289],[189,321,373]])
        bad=y[y.invalid==1]
        self.assertEqual(len(bad),86)
        self.assertTrue(((bad.model=='phi') & (bad.condition=='percent')).all())
        a=pd.read_csv(A/'alternative_items.csv')
        self.assertEqual(len(a),3081)
        self.assertTrue((a.valid_pair+a.missing+a.malformed==1).all())
if __name__=='__main__':unittest.main()
