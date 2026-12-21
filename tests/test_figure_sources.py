"""Offline checks of the plotted records and the two fixed illustrations. Standard library only."""
import json,math,unittest,hashlib,csv
from pathlib import Path
from fractions import Fraction
from collections import Counter,defaultdict
D=Path(__file__).resolve().parents[1]
def rows(i):
    with (D/f'figure_data/Figure_{i}.csv').open(encoding='utf8',newline='')as f:return list(csv.DictReader(f))
class Figures(unittest.TestCase):
    def test_schematics(self):
        for i in (1,4):
            parent=D/'illustrations'
            m=json.loads((parent/f'Figure_{i}_trace.json').read_bytes())
            for ext in ['svg','pdf']:
                b=(parent/f'Figure_{i}.{ext}').read_bytes()
                self.assertEqual(m[ext],hashlib.sha256(b).hexdigest())
                self.assertNotIn(b'<image',b)
                self.assertNotIn(b'/Subtype /Image',b)
            self.assertGreater(m['beziers'],9500)
        p=rows(1)
        self.assertEqual([r['decision'] for r in p],['review','alert'])
        self.assertEqual([(round(float(r['low_pct']),1),round(float(r['high_pct']),1))for r in p],[(2.1,37.9),(42.7,97.6)])
    def test_competing(self):
        r=rows(2)
        self.assertEqual(len(set(q['task']for q in r)),147)
        self.assertEqual(sum(bool(q['example'])for q in r),8)
        counts=Counter()
        for q in r:
            a,b=map(float,(q['bound_low'],q['bound_high']))
            self.assertLessEqual(a,b)
            if q['example']:
                self.assertEqual(sorted(map(float,(q['dissent'],q['other']))),[a,b])
            act='Flag' if a>.3 else 'No flag' if b<=.3 else 'Check'
            self.assertEqual(act,q['decision'])
            counts[act]+=1
        self.assertEqual(counts,{'Check':22,'No flag':123,'Flag':2})
    def test_reader_and_score(self):
        c=rows(6)
        self.assertEqual(Counter(t['panel']for t in c),dict(a=6,b=24))
        for q in c:
            self.assertEqual(int(q['n']),1059)
            if q['panel']=='a':self.assertEqual(float(q['estimate_pct_or_points'])<0,q['metric']=='correct_alert')
        r=rows(7)
        self.assertEqual(Counter(t['panel']for t in r),dict(a=42,b=18))
        self.assertEqual({int(t['n']) for t in r},{375})
    def test_cost(self):
        c=rows(3)
        a=[q for q in c if q['panel']=='a_b']
        self.assertEqual(sum(int(q['tally_checks'])for q in a),178)
        self.assertEqual(sum(int(q['decision_checks'])for q in a),53)
        u=[float(q['displayed_increment'])for q in c if q['panel']=='c']
        self.assertAlmostEqual(u[0]+u[1],u[2])
        self.assertAlmostEqual(u[2]+u[3],u[4])
        self.assertEqual([round(t,2) for t in u],[2.96,-1.71,1.25,-.56,.69])
    def test_stratified_draw(self):
        # Count equiprobable subsets with integer weights. This avoids floating-point convolution.
        samples=[q for q in rows(4)if q['what']=='sample']
        total={0:1}
        den=1
        self.assertEqual(len(samples),4)
        for s in samples:
            g,b,m=(int(s[k])for k in ['gaps','checks','alerts'])
            den*=math.comb(g,b)
            z=defaultdict(int)
            for h in range(m+1):
                w=math.comb(m,h)*math.comb(g-m,b-h)
                for n,r in total.items():z[n+h]+=r*w
            total=z
        self.assertEqual(sum(total.values()),den)
        probs={int(t['retained']):float(t['random_pct'])/100 for t in rows(5) if t['panel']=='c'}
        self.assertEqual(set(probs),set(range(10)))
        for k in probs:self.assertAlmostEqual(probs[k],total[k]/den,places=10)
        mu=sum(k*Fraction(v,den)for k,v in total.items())
        self.assertEqual(round(float(mu),2),4.08)
        self.assertEqual(round(float(9-mu),2),4.92)
        self.assertEqual(round(500*float(9-mu)/1318,2),1.87)
    def test_review_and_funds(self):
        r=rows(5)
        self.assertEqual(len([t for t in r if t['panel']=='a']),66)
        for q in r:
            if q['panel']=='a':
                k=int(q['checks'])
                self.assertAlmostEqual(float(q['random_pct']),100*math.comb(k,3)/math.comb(65,3),places=8)
                self.assertAlmostEqual(float(q['targeted_pct']),100*math.comb(min(k,5),3)/math.comb(5,3),places=8)
        s=rows(8)
        self.assertEqual(len(s),11)
        self.assertEqual(tuple(int(s[0][k])for k in ['flagged_hits','flagged_n','other_hits','other_n']),(14,47,14,461))
        for q in s:self.assertAlmostEqual(float(q['flagged_pct'])-float(q['other_pct']),float(q['gap_points']),places=8)
if __name__=='__main__':unittest.main()

