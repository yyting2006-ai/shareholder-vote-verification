"""Independent arithmetic checks on the tables and displayed analytical results."""
from pathlib import Path
from itertools import combinations,product
from fractions import Fraction as F
from math import comb
import csv,unittest
D=Path(__file__).resolve().parents[1]
def read(name):
    with (D/'analysis'/(name+'.csv')).open(encoding='utf-8-sig',newline='')as f:
        return list(csv.DictReader(f))
class ArticleChecks(unittest.TestCase):
    def test_marginal_value(self):
        for a,p,lam,s,h in product([0,1],[F(0),F(1,8),F(1,2),F(1)],[1,5,20],[F(4,5),F(1)],[F(0),F(1,20)]):
            c=F(1,10)
            loss=lambda y,x:lam*y*(1-x)+(1-y)*x
            g=lam*p*(1-a)+(1-p)*a
            harm=lam*p*a+(1-p)*(1-a)
            before=after=0
            for y,pr in [(0,1-p),(1,p)]:
                change=s if y!=a else h
                before+=pr*loss(y,a)
                after+=pr*((1-change)*loss(y,a)+change*loss(y,1-a)+c)
            self.assertEqual(before-after,s*g-h*harm-c)
    def test_reach(self):
        for g in range(2,10):
            for m,k in product(range(1,g+1),range(g+1)):
                states=[sum(x<m for x in draw) for draw in combinations(range(g),k)]
                self.assertEqual(F(states.count(m),len(states)),F(comb(k,m),comb(g,m)))
                self.assertEqual(m-F(sum(states),len(states)),m*(1-F(k,g)))
        s=[r for r in read('set_items')if r['split']=='mid'and r['policy']=='set'and float(r['cut'])==.3]
        gaps=[r for r in s if int(r['candidate_n'])!=1]
        self.assertEqual((len(s),len(gaps)),(377,65))
        hits=[r for r in gaps if int(r['actual'])]
        self.assertEqual(len(hits),3)
        self.assertEqual(set(r['state']for r in hits),{'conflict'})
        self.assertEqual(sum(r['state']=='conflict'for r in gaps),5)
        self.assertEqual(sum(int(r['unresolved'])for r in gaps),16)
    def test_selective_recounts(self):
        items=[r for r in read('targeted_items') if r['model']=='qwen']
        outputs={(r['kind'],r['route']):r for r in read('targeted_calls')if r['sample']=='pooled'and r['model']=='qwen'}
        self.assertEqual(len(items),len(set(r['task']for r in items)))
        for (kind,route),line in outputs.items():
            votes=[v for v in items if v['kind']==kind]
            calls=tokens=miss=fp=0
            for v in votes:
                use=route=='all' or (route!='none' and v['state']in ('conflict','none')) or (route=='gaps_alerts'and int(v['rule'])==1)
                calls+=use
                if use:tokens+=int(v['total_tokens'])
                act=int(v['recount' if use else 'rule'])
                truth=int(v['truth'])
                fp+=act>truth
                miss+=truth>act
            self.assertEqual([calls,tokens,miss,fp],[int(line[k]) for k in ('requests','tokens','miss','false_alarm')])
    def test_models_and_rows(self):
        a=read('all_requests')
        self.assertEqual(sum(int(r['requests'])for r in a),35340)
        self.assertEqual(sum(int(r['malformed'])for r in a),183)
        self.assertEqual({r['model']for r in a if int(r['malformed'])},{'phi'})
        rates={(r['model'],r['arm'],r['metric']):int(r['total'])for r in read('field_rates') if r['subset']=='all'}
        for model in ('qwen','phi','llama'):
            self.assertGreater(rates[model,'focus','exact'],rates[model,'full','exact'])
            self.assertLess(rates[model,'focus','correct_alert'],rates[model,'full','correct_alert'])
        src=read('probe_summary')
        self.assertEqual(len(src),9)
        for row in src:
            self.assertEqual(sum(int(row[k])for k in ('correct','wrong','unknown')),375)
if __name__=='__main__':unittest.main()

