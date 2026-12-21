"""Make only the decisions shared by all plausible target tallies."""
from fractions import Fraction
import numpy as np
def decision(pairs,advice,threshold=.30):
    assert advice in ['FOR','AGAINST']
    vals=set(pairs);dissent=[]
    for f,a in vals:
        assert min(f,a)>=0 and f+a>0
        dissent.append(Fraction(a if advice=='FOR' else f,a+f))
    if not vals:return None,None,'none'
    cutoff=Fraction(str(threshold));low=min(dissent);high=max(dissent)
    if low<=cutoff<high:return None,None,'conflict'
    return int(low>cutoff),next(iter(vals)) if len(vals)==1 else None,'single' if len(vals)==1 else 'invariant'
def priority(states):
    return np.asarray([{'none':1.,'conflict':2.,'single':0.,'invariant':0.}[v] for v in states])
