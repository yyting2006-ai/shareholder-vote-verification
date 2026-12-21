"""Operational alternatives for a governance analyst.
No outcome or reference-position inputs. Only query strings and the supplied filing.
"""
import re
from dataclasses import dataclass

# A deliberately transparent textual table reader. Independently implemented from
# the DOM-based reference assembly. No issuer-specific rules or cell offsets.
NUM=re.compile(r'(?<![\d,.])(?:\d{1,3}(?:,\d{3})+|\d{1,3}(?:\.\d{3}){2,}|\d{6,12})(?:\.00)?(?!\d)')
def integer(s):
    return int(s.removesuffix('.00').replace(',','').replace('.',''))
def gap_is_column(g):
    if len(g)>85:return False
    h=re.sub(r'\d{1,3}\.\d+\s*%?', ' ', g.lower())
    h=re.sub(r'[^a-z]+',' ',h)
    return set(h.split()) <= set('share shares number of voted vote votes cast for against in favor the abstention abstentions broker non votes abstain abstained'.split())
def paired(text,proposed):
    """Value-only provenance -- two integers in order, regardless of agenda context."""
    if proposed is None:return False
    seen=None
    for m in NUM.finditer(text):
        cur=integer(m[0])
        if seen and (seen[0],cur)==proposed and gap_is_column(text[seen[1]:m.start()]):return True
        seen=cur,m.end()
    return False
def matching_scope(block,target):
    if 'Shareholder proposal' in target:
        n=int(target.split()[-1])
        pattern=rf'(?i)(?<![\w.,])(?:(?:proposal|item|resolution)\s*(?:no\.?|number|#)?\s*[(]?0?{n}\b|\(0?{n}\)|0?{n}\s*[.):\-–]\s)'
        mentions=list(re.finditer(pattern,block))
        return bool(mentions and re.search(r'(?i)(?:share|stock)[ -]?(?:holder|owner)',block))
    if re.search(r'(?i)frequen|say.{0,3}when|one year|(?:share|stock)(?:holder|owner).{0,3}proposal',block):return False
    return bool(re.search(r'(?i)executive.{0,28}compensation|compensation.{0,82}executive|say.{0,4}on.{0,4}pay|advisory.{0,58}compensation',block))
def read(text,target):
    """Each run of consecutive numeric cells can start a tally; require the first two vote roles in order."""
    entries=list(NUM.finditer(text))
    anyrows=[];anchored=[];scope_pairs=[]
    for j in range(len(entries)-1):
        u,v=entries[j:j+2];mid=text[u.end():v.start()]
        if j and gap_is_column(text[entries[j-1].end():u.start()]):continue
        if not gap_is_column(mid): continue
        pair=integer(u[0]),integer(v[0])
        if min(pair)<=0:continue
        anyrows.append(pair)
        prev=entries[j-1].end() if j else 0
        context=text[max(prev,u.start()-500):u.start()]
        if not matching_scope(context,target):continue
        scope_pairs.append(pair)
        cols=context[-150:]+text[u.start():v.end()+32]
        if not re.search(r'(?i)\b(?:for|favor)\b.{0,62}\bagainst\b',cols):continue
        anchored.append(pair)
    def singleton(xs):
        return xs[0] if len(set(xs))==1 else None
    return {'bound':singleton(anchored),'loose':singleton(scope_pairs),'n_anchors':len(set(anchored)),
            'n_scope':len(set(scope_pairs)), 'n_rows':len(anyrows)}
def oppose(pair,rec):
    if pair is None or sum(pair)<=0:return None
    return pair[0 if rec=='AGAINST' else 1]/sum(pair)
def screen(d,q=.30):
    return None if d is None else int(d>q)
def verified(text,target,rec,for_votes,against_votes,alert,winner):
    proposed=(for_votes,against_votes) if type(for_votes)==int and type(against_votes)==int and min(for_votes,against_votes)>=0 and for_votes+against_votes>0 else None
    check=read(text,target)
    anchor=check['bound'];loose=check['loose']
    literal=proposed if paired(text,proposed) else None
    agreed=proposed if proposed and proposed==anchor else None
    rescue=anchor or literal
    action={'YES':1,'NO':0}.get(alert)
    vals={'reported':proposed,'literal':literal,'anchor':anchor,'loose':loose,'agreed':agreed,'rescue':rescue}
    out={k+'_rate':oppose(v,rec) for k,v in vals.items()}
    out.update(direct=action,winner_prior=int(winner==rec) if winner in ('FOR','AGAINST') else None,
        bound_match=bool(anchor and anchor==proposed),bound_found=anchor is not None,
        hits=check['n_anchors'],scope_hits=check['n_scope'],numeric_rows=check['n_rows'],
        pair_seen=literal is not None,pair_valid=proposed is not None,anchor_F=anchor[0] if anchor else None,anchor_A=anchor[1] if anchor else None,
        loose_F=loose[0] if loose else None,loose_A=loose[1] if loose else None)
    return out
