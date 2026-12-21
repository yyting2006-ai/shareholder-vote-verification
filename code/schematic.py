"""Verify and install the two vector illustrations and recreate their numerical source tables.
They are fixed full-canvas traces of generated explanatory artwork. No image model runs in replay.
"""
from chart_style import *
from pathways import lottery
import hashlib,shutil
def install(n):
    r=D/'illustrations'
    identity=json.loads((r/f'Figure_{n}_trace.json').read_text(encoding='utf8'))
    for ext,dest in [('svg',SVG),('pdf',FIG)]:
        p=r/f'Figure_{n}.{ext}'
        b=p.read_bytes()
        assert hashlib.sha256(b).hexdigest()==identity[ext]
        if ext=='svg':
            assert b'<image' not in b and b'<path' in b and b'base64'not in b
        else:assert b'/Image'not in b
        shutil.copyfile(p,dest/p.name)
    print('Verified fixed illustration',n,flush=True)
def workflow():
    item=read('set_items').query("policy=='set' and split=='later' and cut==.3").set_index('task')
    rows=[]
    for uid,label,low,high,state in [('ANET-2025-05-30-PAY','Arista Networks',2.1,37.9,'conflict'),
                                       ('CVS-2025-05-15-SH04','CVS Health',42.7,97.6,'invariant')]:
        r=item.loc[uid]
        assert r.candidate_n==2 and r.includes_truth==1 and r.state==state
        assert (round(r.bound_low*100,1),round(r.bound_high*100,1))==(low,high)
        assert bool(r.actual) and (r.rec=='FOR')==(label=='Arista Networks')
        rows.append(dict(task=uid,company=label,rec=r.rec,for_count=r.F,against_count=r.A,threshold=30,
             low_pct=100*r.bound_low,high_pct=100*r.bound_high,decision='review'if r.unresolved else 'alert'))
    datafile(1,rows)
    install(1)
def pooled():
    dist,mu,rows=lottery()
    assert abs(round(mu,2)-4.08)<1e-8
    assert [(r['gaps'],r['checks'],r['alerts'])for r in rows if r['what']=='state']==[(125,0,2),(22,22,7),(31,31,0)]
    assert sum(r['gaps']for r in rows if r['what']=='sample')==178
    assert sum(r['checks'] for r in rows if r['what']=='sample')==53
    datafile(4,[r for r in rows if r['what']!='conditional_probability'])
    install(4)
if __name__=='__main__':workflow();pooled()
