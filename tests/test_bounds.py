"""Tests using independent replay policies and enumeration on small artificial queues.
Synthetic examples test arithmetic only. No time observation enters an outcome table.
"""
import csv,sys,unittest,math
from itertools import combinations
from fractions import Fraction as F
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'code'))
from review_bounds import critical,expected_inputs,reach_all
class BoundChecks(unittest.TestCase):
    def test_enumeration(self):
        # One meeting serving two proposals, one serving three, one serving one.
        group={0:'m1',1:'m1',2:'m2',3:'m3',4:'m3',5:'m3'}
        info={'m1':(300,10),'m2':(700,11),'m3':(100,34)}
        for amount in range(len(group)+1):
            vec=expected_inputs(group,amount,info)
            totals=[]
            for chosen in combinations(group,amount):
                opened={group[i]for i in chosen}
                totals.append([len(chosen),len(opened),*[sum(info[v][j] for v in opened)for j in (0,1)]])
            averages=[F(sum(x),len(x))for x in zip(*totals)]
            self.assertEqual([vec[k]for k in ['checks','reports','tokens','numbers']],averages)
    def test_all_rows_against_policies(self):
        a=ROOT/'analysis'
        f=pd.read_csv(a/'review_bounds.csv')
        size=pd.read_csv(ROOT/'data/passage_sizes.csv')
        logs=pd.read_csv(a/'set_items.csv').merge(size,on='task',validate='many_to_one')
        self.assertEqual(len(f),16)
        self.assertEqual(set(f.split),{'later','external','reserve','mid'})
        self.assertTrue((f.min_reduction_pct>0).all())
        for r in f.itertuples():
            z=logs[(logs.split==r.split)&(logs.cut==r.threshold_pct/100)]
            u=z[(z.policy=='unique')&(z.unresolved==1)]
            q=z[(z.policy=='set')&(z.unresolved==1)]
            self.assertLessEqual(set(q.task),set(u.task))
            self.assertEqual((len(u),len(q),int(q.actual.sum())),(r.gaps,r.required,int(u[u.task.isin(q.task)].actual.sum())))
            self.assertEqual(r.uniform_checks,min(len(u),r.n//10))
            # For the four observed portfolios a partially sampled queue contains
            # one proposal per report. Otherwise all gaps are selected.
            d=u.drop_duplicates('meeting')
            if r.uniform_checks<len(u):self.assertEqual(len(d),len(u))
            e=q.drop_duplicates('meeting')
            expected=[r.uniform_checks,len(d)*r.uniform_checks/len(u),d.words.sum()*r.uniform_checks/len(u),d.numerical.sum()*r.uniform_checks/len(u)]
            observed=[len(q),len(e),e.words.sum(),e.numerical.sum()]
            delta=[]
            for metric,tgt,ref in zip(['checks','reports','tokens','numbers'],observed,expected):
                self.assertEqual(tgt,getattr(r,'decision_'+metric))
                self.assertAlmostEqual(ref,getattr(r,'random_'+metric))
                delta.append(100*(1-tgt/ref))
            self.assertAlmostEqual(min(delta),r.min_reduction_pct)
            self.assertAlmostEqual(max(delta),r.max_reduction_pct)
    def test_reach(self):
        for n in range(2,10):
            for k in range(1,n+1):
                samples=list(map(set,combinations(range(n),k)))
                for m in range(1,n+1):
                    targets=set(range(m))
                    self.assertEqual(reach_all(n,m,k),F(sum(targets<=q for q in samples),len(samples)))
        self.assertIsNone(reach_all(12,0,4))
        r=pd.read_csv(ROOT/'analysis/review_bounds.csv')
        x=r[(r.split=='mid') & (r.threshold_pct==30)].iloc[0]
        self.assertEqual([x.gap_alerts,x.unresolved_alerts,x.targeted_reach_all],[3,3,1])
        self.assertAlmostEqual(x.uniform_reach_all_cap,math.comb(62,34)/math.comb(65,37))
        self.assertAlmostEqual(x.uniform_reach_all_matched,math.comb(62,13)/math.comb(65,16))
        self.assertAlmostEqual(x.uniform_reach_all_matched,1/78)
    def test_break_even(self):
        self.assertEqual(critical(65,16,37),F(259,64))
        self.assertEqual(critical(34,7,19),F(171,35))
        self.assertEqual(critical(53,14,37),F(1443,224))
        self.assertIsNone(critical(26,16,26))
        for n in range(2,14):
            for d in range(1,n):
                for k in range(d,n):
                    b=critical(n,d,k)
                    for h in (b/2,b,2*b):
                        self.assertEqual((d*h<k*(d*h+n-d)/n),h<b)
                        self.assertEqual((d*h==k*(d*h+n-d)/n),h==b)
        with self.assertRaises(ValueError):critical(5,3,2)
    def test_examples(self):
        r=pd.read_csv(ROOT/'analysis/review_ratios.csv')
        x=r[(r.split=='mid')&(r.threshold_pct==30)].set_index('ratio')
        self.assertAlmostEqual(x.loc[4.046875,'change_pct'],0)
        self.assertEqual(round(x.loc[4.,'change_pct'],1),.5)
        self.assertEqual(round(x.loc[5.,'change_pct'],1),-8.9)
        self.assertEqual(x.loc[5.,'result'],'higher')
        self.assertEqual(x.loc[1.,'decision_time'],16)
        self.assertEqual(x.loc[1.,'uniform_time'],37)
if __name__=='__main__':unittest.main()
