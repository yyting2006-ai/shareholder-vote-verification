"""Independent arithmetic and provenance checks for the secondary analyses."""
from pathlib import Path
import csv, unittest, math, sys
from fractions import Fraction as F
import numpy as np
import pandas as pd
BASE=Path(__file__).resolve().parents[1]
A=BASE/'analysis'
NAMES=['later','external','reserve','mid']
def read(name):
    return pd.read_csv(A/(name+'.csv'))
def inputs():
    x=read('set_items')
    x=x.loc[(x['policy']=='set')&(x['cut']==.30)&x['split'].isin(NAMES)].copy()
    assert x.task.is_unique
    # Derive actions from integer counts and extreme candidate shares.
    x['gold']=np.where(x.rec=='FOR',x.A,x.F)*10>3*(x.A+x.F)
    x['s']=x.candidate_n==1
    x['e']=x.candidate_n==0
    x['hi']=(x.candidate_n>1)&(x.bound_low>.30)
    x['lo']=(x.candidate_n>1)&(x.bound_high<=.30)
    x['c']=~(x.s|x.e|x.hi|x.lo)
    x['needs']=x.c|x.e
    return x
class Recheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x=inputs()
        cls.g=read('review_pooled').set_index('sample')
        cls.intv=read('review_pooled_intervals').set_index(['population','metric'])
    def test_disjoint_firms_and_alerts(self):
        x=self.x
        self.assertEqual((len(x),x.symbol.nunique(),int(x.gold.sum())),(1318,853,83))
        self.assertTrue((x.gold==x.actual.astype(bool)).all())
        self.assertEqual(x.groupby('symbol').split.nunique().max(),1)
        z=x.loc[~x.s & x.gold]
        self.assertEqual((len(z),z.symbol.nunique(),int(z.c.sum()),int(z.e.sum())),(9,7,7,0))
        self.assertEqual(set(z.loc[z.hi,'symbol']),{'CVS'})
        self.assertEqual([int(x.loc[(x.split==u)&(x.kind=='PAY'),'gold'].sum())for u in NAMES],[18,8,18,9])
        self.assertEqual([int(v.sum())for v in (x.c,x.e,x.lo|x.hi)],[22,31,125])
    def test_single_matches(self):
        z=self.x[self.x.s].copy()
        z['bad']=z.F.ne(z.published_f)|z.A.ne(z.published_a)
        decision=(np.where(z.rec=='FOR',z.published_a,z.published_f)*10>3*(z.published_f+z.published_a))
        for sample,total,incorrect in zip(NAMES,(349,156,323,312),(0,0,0,4)):
            q=z.loc[z.split.eq(sample)]
            self.assertEqual((len(q),int(q.bad.sum())),(total,incorrect))
            self.assertEqual((total,incorrect),tuple(self.g.loc[sample,['singles','bad_singles']]))
        self.assertEqual(z.loc[z.gold!=decision,'symbol'].tolist(),['UGI'])
        self.assertEqual(int((decision&~z.gold).sum()),1)
    def test_independent_lottery(self):
        # Sum exact hypergeometric expectations over the four observed strata.
        def mean_alerts(g,m,k):
            return sum(F(h*math.comb(m,h)*math.comb(g-m,k-h),math.comb(g,k))
                       for h in range(max(0,k+m-g),min(m,k)+1))
        d=0;k=0;eq=F(0);cap=F(0);flags=F(0)
        for name in NAMES:
            x=self.x.loc[self.x.split==name]; count=int((~x.s).sum())
            checks=int(x.needs.sum()); budget=min(len(x)//10,count)
            m=int(x.loc[~x.s,'gold'].sum());r=int(x.loc[x.needs,'gold'].sum())
            self.assertLessEqual(checks,budget)
            self.assertEqual((checks,budget,m,r),tuple(self.g.loc[name,['checks','cap_checks','gap_alerts','decision_alerts']]))
            d+=checks;k+=budget
            eq+=mean_alerts(count,m,checks);cap+=mean_alerts(count,m,budget)
            flags+=mean_alerts(count,r,checks)
        self.assertEqual((d,k),(53,119))
        p=self.g.loc['pooled']
        for actual,expected in [('target_protected',9),('target_reached',7),('equal_reached',eq),('equal_gain_alerts',9-eq),
          ('equal_extra_referred',7-eq),('equal_extra_decision_alerts',7-flags),('cap_gain_alerts',9-cap),
          ('equal_gain_loss100',(9-eq)*500/1318),('cap_gain_loss100',((9-cap)*500+10*(k-d))/1318),
          ('equal_gain_equal_flags_loss100',(7-flags)*500/1318),('target_loss100',F(100+10*d,1318))]:
            self.assertAlmostEqual(p[actual],float(expected),places=9,msg=actual)
    def test_primary_intervals(self):
        for key,ref in {'equal_gain_alerts':(4.92,1.49,9.67),'equal_gain_loss100':(1.87,.56,3.73),
                         'equal_extra_referred':(2.92,-.80,7.01),'equal_extra_decision_alerts':(4.15,1.09,7.74),
                         'cap_gain_loss100':(1.11,.59,1.93),'cap_gain_alerts':(1.59,.23,3.90)}.items():
            row=self.intv.loc[('pooled',key)]
            self.assertEqual((row.valid,row.undefined),(10000,0))
            self.assertEqual(tuple(round(row[i],2)for i in ['estimate','lo','hi']),ref)
        raw=self.intv.loc['pooled']
        self.assertEqual(raw.loc['equal_gain_coverage_pp','undefined'],10)
        l=read('review_leave_firm')
        self.assertEqual(set(l.symbol),set(self.x.symbol))
        self.assertEqual(len(l),853)
        self.assertGreater(l.equal_gain_loss100.min(),0)
    def test_corner_cases(self):
        r=read('review_crossovers')
        self.assertEqual(len(r),160)
        for x in r.itertuples():
            lam,c,h,s=x.miss_weight,x.check_price,x.harm,x.correction
            # Loss of nearest, common, and unique policies under the integer counts.
            p1=1+11*(h+c)
            p2=1+13*h+3*lam*(1-s)+16*c
            p3=1+37*c+3*lam-37*(3*lam*s-62*h)/65
            self.assertLess(p1,p2);self.assertLess(p2,p3)
            self.assertAlmostEqual(100*(p2-p1)/377,x.set_minus_nearest100,9)
            self.assertAlmostEqual(100*(p3-p2)/377,x.unique_minus_set100,9)
            self.assertAlmostEqual(x.correction_break_even_vs_unchecked,(16*c+13*h)/(3*lam),9)
    def test_direct_screen_refits(self):
        d=read('review_refit')
        self.assertEqual(len(d),18)
        self.assertTrue(((d.n_issuers==94)&(d.shared_issuers==88)&(d.retained==10000)&(d.degenerate==0)).all())
        self.assertLess(d.archived_max_deviation.max(),1e-7)
        for row in d[d.screen.eq('direct')].itertuples():
            self.assertEqual(tuple(round(v,2) for v in [row.point,row.joint_refit_lo,row.joint_refit_hi,row.standardized]),
              dict(qwen=(22.59,15.75,32.86,24.73),phi=(29.03,19.53,39.62,29.03),llama=(32.47,22.53,42.43,34.60))[row.model])
    def test_calibration(self):
        d=read('review_calibration')
        for sample,file in [('later','policy_inputs'),('mid','mid_scored')]:
            z=read(file)
            for row in d.loc[d['sample']==sample].itertuples():
                r=z.loc[z.model==row.model]
                self.assertEqual((len(r),r.target.sum()),(row.n,row.alerts))
                self.assertAlmostEqual(r.p_all.mean(),row.mean_predicted,8)
                self.assertAlmostEqual(((r.p_all-r.target)**2).mean(),row.brier,8)
                self.assertAlmostEqual((r.p_all-r.target).mean()*100,row.signed_difference_pp,7)
if __name__=='__main__':
    unittest.main()
