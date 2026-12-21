"""Quality gates for frozen data, independent checks, loss and queue arithmetic."""
import unittest,sys,json,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'code'))
import numpy as np
import pandas as pd
from filings import DATA,D,sha,lines,records
from readout import read,oppose,paired,screen,verified
from decisions import signals,weights,replay,describe,train,heldout,numerical
from resample import draws,review_curve
from generate import valid
class Check(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.obs=pd.read_csv(DATA/'items.csv')
    cls.prompts=lines(DATA/'inputs.jsonl')
    cls.L={(x['task'],x['condition']):x['prompt'] for x in cls.prompts}
 def test_integrity(self):
    for k in ('locked','external_frame_lock','queue_lock'):
        lock=json.loads((D/'protocol'/f'{k}.json').read_bytes())
        for p,h in lock['files'].items():self.assertEqual(sha((D/p).read_bytes()),h,p)
 def test_temporal(self):
    d=self.obs
    self.assertEqual(d.task.nunique(),len(d))
    self.assertEqual((len(d),d.symbol.nunique(),d.meeting.nunique()),(1059,94,426))
    self.assertEqual(d[d.year.ge(2025)].shape[0],375)
    self.assertTrue((d[d.pilot==1].year<2025).all())
    self.assertTrue((d.proxy_date<d.date).all() and (d.date<=d.vote_date).all())
    self.assertFalse((d.F==d.A).any())
    self.assertEqual(len(set(d.symbol)&set(pd.read_csv(D/'external/frame.csv').symbol)),0)
 def test_ledger(self):
    d=self.obs
    self.assertTrue(np.array_equal(np.where(d.rec=='FOR',d.A,d.F)*10>3*(d.F+d.A),d.alert))
    self.assertEqual(d.alert.sum(),203)
    self.assertEqual(int(d[d.year.ge(2025)].alert.sum()),48)
    self.assertTrue(np.array_equal(np.where(d.F>d.A,'FOR','AGAINST'),d.winner))
    self.assertTrue((d[d.kind=='SH'].rec=='AGAINST').all())
    self.assertTrue((d[d.kind=='PAY'].rec=='FOR').all())
    self.assertEqual(len(records(DATA/'source_checks.csv')),len(d))
    self.assertTrue(all(t['proxy']=='direct' and t['return_pair']!='inspect' for t in records(DATA/'source_checks.csv')))
 def test_source_blind(self):
    for row in self.obs.itertuples():
        b=self.L[row.task,'blind']
        self.assertNotIn('Voting report',b)
        self.assertEqual(b.replace('[withheld]',row.rec),self.L[row.task,'advice'])
        self.assertEqual(b.replace('[withheld]','AGAINST' if row.rec=='FOR' else 'FOR'),self.L[row.task,'flipped'])
        self.assertNotIn(str(row.F),b);self.assertNotIn(str(row.A),b)
 def test_event_link(self):
    meta=self.obs.set_index('task')
    self.assertEqual(len(self.L),6143)
    for row in self.obs.itertuples():
        if pd.notna(row.sibling):
            self.assertEqual(meta.loc[row.sibling,'meeting'],row.meeting)
            self.assertNotEqual(row.task,row.sibling)
            self.assertNotIn(f'{row.F:,}',self.L[row.task,'sibling'])
            self.assertIn(f"{meta.loc[row.sibling,'F']:,}",self.L[row.task,'sibling'])
        self.assertIn(f'{row.F:,}',self.L[row.task,'focus'])
        self.assertIn(f'{row.A:,}',self.L[row.task,'focus'])
 def test_distinguishable_items(self):
    from readout import matching_scope
    x={r['task']:r for r in lines(DATA/'items.jsonl')}
    evidence=json.loads((DATA/'evidence.json').read_bytes())
    n=same=0
    for r in x.values():
        if not r['sibling']:continue
        other=x[r['sibling']]
        cue=evidence[other['task']]['agenda']
        self.assertIn(cue,self.L[r['task'],'sibling'])
        self.assertTrue(matching_scope(cue,other['target']))
        self.assertFalse(matching_scope(cue,r['target']))
        self.assertNotEqual((r['F'],r['A']),(other['F'],other['A']))
        n+=1;same+=r['kind']==other['kind']
    self.assertEqual((n,same),(848,583))
 def test_truth_conventions(self):
    self.assertEqual(screen(oppose((70,30),'FOR')),0)
    self.assertEqual(screen(oppose((31,69),'AGAINST')),1)
    self.assertIsNone(screen(None))
    self.assertIsNone(oppose(None,'FOR'))
    self.assertTrue(valid(dict(winner='FOR',for_votes=2,against_votes=1,alert='YES')))
    self.assertFalse(valid(dict(winner='UNKNOWN',for_votes=True,against_votes=None,alert='UNKNOWN')))
 def test_specific_scope(self):
    r='3. Shareholder Proposal For Against 1,234,567 6,543,210 44,712 4. Shareholder Proposal For Against 4,567,890 1,230,567 44,112'
    self.assertTrue(paired(r,(1234567,6543210)))
    self.assertFalse(paired(r,(1234567,1230567)))
    self.assertEqual(read(r,'Shareholder proposal No. 4')['bound'],(4567890,1230567))
    self.assertIsNone(read(r,'Shareholder proposal No. 5')['bound'])
    self.assertEqual(verified(r,'Shareholder proposal No. 4','AGAINST',1234567,6543210,'NO','AGAINST')['agreed_rate'],None)
 def test_decomposition(self):
    z=pd.DataFrame({'a':[0,None,1,0,1,1,None],'target':[1,1,0,0,1,0,0]})
    v=describe(z,'a')
    self.assertAlmostEqual(v['classification']+v['selection'],v['bias'])
    self.assertEqual(v['missed_silent'],2)
 def test_review(self):
    x=pd.DataFrame({'target':[1,1,0,0,1],'anchor':[1,np.nan,1,0,0],'direct':[1,np.nan,1,0,0]})
    s=signals(x,'anchor',np.array([1.,.3,.25,.1,.4]))
    self.assertAlmostEqual(replay(s,'uniform',0)['loss100'],220)
    self.assertAlmostEqual(replay(s,'uniform',.20)['loss100'],178)
    self.assertAlmostEqual(replay(s,'risk',1)['loss100'],10)
    self.assertEqual(replay(s,'risk',.2)['missed'],1)
    self.assertEqual(replay(s,'risk',.2)['reviews'],1)
    self.assertAlmostEqual(replay(s,'risk',.2,success=.9)['missed'],1.1)
    self.assertAlmostEqual(replay(s,'oracle',.4)['loss100'],24)
    self.assertAlmostEqual(sum(weights(np.array([1,2,2,2,3]),3)),3)
    self.assertAlmostEqual(weights(np.array([1,2,2,2,3]),3)[1],2/3)
 def test_bootstrap_quota(self):
    x=pd.DataFrame({'target':[1,1,0,0,1],'anchor':[1,np.nan,1,0,0],'direct':[1,np.nan,1,0,0]})
    s=signals(x,'anchor',np.array([.6,.3,.25,.1,.3]))
    w=draws(['a','a','b','c','d'],n=20)
    self.assertTrue((w[:,0]==w[:,1]).all())
    for b in (0,.2,.4,.8,1):
        for m in ('risk','uniform','empty','oracle'):
            vals=review_curve(w,s,m,b)
            for i,row in enumerate(w):
                ex={k:np.repeat(v,row) for k,v in s.items()}
                self.assertAlmostEqual(vals[i],replay(ex,m,b)['loss100'])
if __name__=='__main__':unittest.main()
