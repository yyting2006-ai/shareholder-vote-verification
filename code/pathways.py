"""Exact retention distribution for independent random draws from the four gap sets."""
from chart_style import *
def lottery():
    rows=read('review_pooled').set_index('sample')
    it=read('set_items').query("policy=='set' and cut==.30 and split!='earlier'")
    live=it[~it.state.eq('single')]
    assert it.task.is_unique and it.symbol.nunique()==853
    raw=rows.loc['pooled']
    assert (len(it),len(live),int(live.actual.sum()))==(raw.n,raw.gaps,raw.gap_alerts)
    assert (raw.n,raw.gaps,raw.checks,raw.target_protected,raw.target_reached)==(1318,178,53,9,7)
    assert list(live.query('actual==1 and state=="invariant"').symbol)==['CVS','CVS']
    distribution=np.array([1.])
    records=[];cells=[]
    for k,l in GROUPS:
        r=rows.loc[k]
        g,m,b=map(int,[r.gaps,r.gap_alerts,r.checks])
        x=live[live.split.eq(k)]
        assert len(x)==g and x.actual.sum()==m and x.unresolved.sum()==b
        v=[math.comb(m,h)*math.comb(g-m,b-h)/math.comb(g,b)if 0<=b-h<=g-m else 0 for h in range(m+1)]
        distribution=np.convolve(distribution,v)
        assert np.isclose(sum(v),1)and np.isclose(np.dot(np.arange(len(v)),v),r.equal_reached)
        cells.append((l,g,b,m,b*m/g))
        records.append(dict(what='sample',sample=k,gaps=g,checks=b,alerts=m,expected_count=b*m/g))
    assert len(distribution)==10 and np.isclose(distribution.sum(),1)
    mu=np.dot(distribution,np.arange(10))
    assert np.isclose(mu,raw.equal_reached) and np.isclose(9-mu,raw.equal_gain_alerts)
    for n,p in enumerate(distribution):
        records.append(dict(what='conditional_probability',retained=n,probability=p))
    for state in ('invariant','conflict','none'):
        q=live[live.state.eq(state)]
        records.append(dict(what='state',state=state,gaps=len(q),checks=int(q.unresolved.sum()),alerts=int(q.actual.sum())))
    return distribution,mu,records
