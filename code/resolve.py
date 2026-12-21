"""Two policies for resolving a nonunique agenda match. No count labels or spans."""
from readout import read,NUM,gap_is_column,integer,matching_scope
from collections import Counter
import re
def candidates(text,target):
    rows=list(NUM.finditer(text));eligible={}
    for j,(u,v) in enumerate(zip(rows,rows[1:])):
        if j and gap_is_column(text[rows[j-1].end():u.start()]):continue
        if not gap_is_column(text[u.end():v.start()]):continue
        pair=(integer(u[0]),integer(v[0]))
        if min(pair)<=0:continue
        left=rows[j-1].end() if j else 0
        scope=text[max(left,u.start()-500):u.start()]
        if not matching_scope(scope,target):continue
        if 'Shareholder proposal' in target:
            n=int(target.split()[-1])
            token=rf'(?i)(?<![\w.,])(?:(?:proposal|item|resolution)\s*(?:no\.?|number|#)?\s*[(]?0?{n}\b|\(0?{n}\)|0?{n}\s*[.):\-–]\s)'
        else:
            token=r'(?i)executive.{0,28}compensation|compensation.{0,82}executive|say.{0,4}on.{0,4}pay|advisory.{0,58}compensation'
        # Look ahead so overlapping cues count. Distance always refers to the same local field.
        ends=[x.end(1) for x in re.finditer('(?=('+token[4:]+'))',scope,re.I)]
        gap=len(scope)-max(ends)
        eligible[pair]=min(eligible.get(pair,501),gap)
    control=read(text,target)
    assert len(eligible)==control['n_scope']
    if len(eligible)==1:assert next(iter(eligible))==control['loose']
    return eligible
def resolve(eligible,model_pairs):
    if len(eligible)<=1:
        v=next(iter(eligible),None);return v,v
    best=min(eligible.values())
    near=[pair for pair,d in eligible.items() if d==best]
    agreed=[pair for pair,n in Counter(model_pairs).items() if n>=2 and pair in eligible]
    return near[0] if len(near)==1 else None, agreed[0] if len(agreed)==1 else None
