"""Portable sample-flow accounts and an audit of the amendments in collection metadata.
Annotation notes describe inspection of specified public filings, not independent ratings.
"""
from datetime import date
from pathlib import Path
from filings import D,DATA,RAW,records,lines,sha,writecsv
from collections import Counter
import sys
AMEND={
 ('ABT','2023-06-09'):'Board choice of annual frequency',
 ('ABT','2023-09-01'):'Correction to one director election',
 ('AMD','2025-06-03'):'Charter and officer exculpation',
 ('COF','2023-07-26'):'Charter amendment',
 ('HSY','2025-05-09'):'Director slate',
 ('BRKR','2026-05-29'):'Cover page tagging. Target counts repeated',
 ('BROS','2026-05-19'):'Cover page address. Target counts repeated'}
PROXY={
 ('BAC',2023):'Pay versus performance table formatting and values',
 ('GILD',2023):'Employee plan and voting standard',
 ('INTC',2026):'Affirmative recommendation on advisory pay retained',
 ('LMT',2024):'Proponent wording and links. Board opposition on proposals 4 to 6 explicitly preserved',
 ('UBER',2025):'Inline XBRL tagging',
 ('UBER',2026):'Committee membership correction',
 ('TXT',2026):'Director tenure and disclosure tagging. Board pay recommendation corroborated in proxy card',
 ('AIG',2025):'Affirmative pay recommendation corroborated',
 ('STX',2025):'Amounts under the potential termination payments table',
 ('ILMN',2025):'Voting standards and abstentions',
 ('ES',2025):'Pay recommendation for proposal 2 corroborated',
 ('HUM',2026):'Affirmative pay recommendation corroborated',
 ('MPWR',2025):'Approval and treatment of abstentions for a separate proposal',
 ('CHE',2026):'Affirmative pay recommendation corroborated',
 ('RLI',2026):'Board experience table formatting',
 ('SCI',2026):'Voting standards. Pay recommendation corroborated'}
FREQUENCY={'BA','FDX','HD','MO','TSLA','UNH','APO','NCLH','BJ'}
def public_details():
    for root,source,dest,skip in [
            (DATA,'column_followup.csv','role_checks.csv',['source']),
            (DATA,'proxy_matches.csv','match_index.csv',['evidence','ballot']),
            (D/'external','verification.csv','external_checks.csv',['px','raw'])]:
        rows=[{k:v for k,v in r.items() if k not in skip} for r in records(root/source)]
        writecsv(DATA/dest,rows)
    marks=[]
    for root in [DATA,D/'external',D/'reserve',D/'mid']:
        eligible=lines(root/'items.jsonl')
        for r in records(root/'metadata.csv'):
            if r['form'] not in ('8-K/A','DEFR14A'):continue
            sym=r['symbol'];dt=r['filingDate'];ann=r['form']=='8-K/A'
            common=[x for x in eligible if x['symbol']==sym and (x['date']==r['reportDate'] if ann else
                    0<=(date.fromisoformat(x['date'])-date.fromisoformat(dt)).days<=130)]
            path=RAW/r['path']
            note='No eligible meeting by issuer and exact report date or premeeting proxy window'
            if common:
                assert path.is_file()
                if ann:
                    note=AMEND.get((sym,dt))
                    if note is None:
                        assert sym in FREQUENCY,(sym,dt)
                        note='Frequency of advisory votes'
                else:note=PROXY[sym,int(dt[:4])]
            marks.append(dict(group=root.name,symbol=sym,date=dt,form=r['form'],identifier=r['accessionNumber'],
                     url=r['url'],linked=len(common),items='|'.join(i['task'] for i in common),
                     note=note,sha256=sha(path.read_bytes()) if path.exists() else ''))
    writecsv(DATA/'amendment_review.csv',marks)
    print('Amendment check',Counter((r['form'],bool(r['linked'])) for r in marks))
def run():
    out=[]
    allrows=[]
    for root in [DATA,D/'external',D/'reserve',D/'mid']:
        entries=lines(root/'items.jsonl')
        assert all('http' in t['proxy_url'] and 'http' in t['vote_url'] for t in entries)
        owners=records(DATA/'universe.csv') if root==DATA else records(root/'frame.csv')
        pairs=records(root/'pairs.csv');excl=records(root/'excluded.csv') if root!=DATA else records(DATA/'omissions.csv')
        out.append(dict(group=root.name,frame_companies=len(set(o['symbol'] for o in owners)),candidate_document_pairs=len(pairs),
                      matched_issuers=len(set(u['symbol'] for u in pairs)),exclusions=len(excl),
                      exclusion_unit='proposal' if root==DATA else 'firm' if root.name=='external' else 'document pair',
                      retained_proposals=len(entries),retained_meetings=len(set(z['meeting'] for z in entries)),
                      retained_issuers=len(set(z['symbol'] for z in entries))))
        allrows.extend(entries)
    writecsv(D/'analysis'/'sample_flow.csv',out)
    table=[]
    for label in ['earlier','later','external','reserve','mid','all']:
        t=[x for x in allrows if x['split']==label or label=='all']
        table.append(dict(sample=label,n=len(t),companies=len(set(u['symbol'] for u in t)),registrants=len(set(int(u['cik'])for u in t)),
                meetings=len(set(u['meeting'] for u in t)),pay=sum(z['kind']=='PAY'for z in t),shareholder=sum(z['kind']=='SH'for z in t),
                alerts=sum(z['alert']for z in t),opposing_majority=sum(z['dissent']>.5 for z in t)))
    writecsv(D/'analysis'/'cohorts.csv',table)
    print(out,table[-1])
if __name__=='__main__':
    if '--prepare'in sys.argv:public_details()
    run()
