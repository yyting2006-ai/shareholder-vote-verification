"""Tables for selective recounts and the controlled decision probe, generated from logged responses."""
from pathlib import Path
import csv
D=Path(__file__).resolve().parents[1]
def rows(nm):
    with (D/'analysis'/nm).open(encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
def render(name,macro,lines):
    p=D/'manuscript'
    p.mkdir(exist_ok=True)
    (p/(name+'.tex')).write_text(r'\newcommand{'+chr(92)+macro+'}{%\n'+'\n'.join(lines)+'\n}\n',encoding='utf8')
def table():
    import retained
    retained.generate()
    q={(r['kind'],r['route']):r for r in rows('targeted_calls.csv') if r['model']=='qwen'and r['sample']=='pooled'}
    assert len(q)==8
    out=[]
    for route,label in [('none','None'),('gaps','Undecided'),('gaps_alerts','Undecided + alerts'),('all','All proposals')]:
        l=[label]
        for task,n in [('PAY',1115),('SH',203)]:
            r=q[task,route]
            assert int(r['n'])==n and int(r['tokens'])==int(r['prompt_tokens'])+int(r['completion_tokens'])
            assert int(r['loss'])==5*int(r['miss'])+int(r['false_alarm'])
            l.extend([f'{int(r[a]):,}' for a in ['requests','tokens','miss','false_alarm']])
        out.append(' & '.join(l)+r' \\')
    render('routing_rows','RoutingRows',out)
    q={(r['condition'],r['model']):r for r in rows('probe_summary.csv')}
    out=[]
    for key,lab in [('raw','Counts and recommendation'),('opposition','Opposing votes and total'),('percent','Dissent percentage')]:
        l=[lab]
        for model in ['qwen','phi','llama']:
            r=q[key,model]
            assert int(r['correct'])+int(r['wrong'])+int(r['unknown'])==int(r['n'])==375
            l.append(r['correct'])
        out.append(' & '.join(l)+r' \\')
    render('probe_rows','ProbeRows',out)
if __name__=='__main__':table()

