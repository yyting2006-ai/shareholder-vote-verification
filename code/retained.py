from pathlib import Path
import csv,math
D=Path(__file__).resolve().parents[1]
def generate():
    with (D/'analysis/review_pooled.csv').open(encoding='utf8',newline='')as f:x=list(csv.DictReader(f))
    assert [r['sample']for r in x]==['later','external','reserve','mid','pooled']
    out=[];lines=[]
    for r,label in zip(x,['Later','Outside','Reserve','Mid-cap','Combined']):
        n,g,d,m,c,e,u,hit=map(int,(r[j]for j in 'n gaps checks gap_alerts conflicts empty agreed target_protected'.split()))
        assert d==c+e and g==u+c+e and m==hit and int(r['agreed_alerts'])+int(r['target_reached'])==m
        val=float(r['equal_reached'])
        if label!='Combined':assert math.isclose(d*m/g,val)
        if label=='Combined':lines.append(chr(92)+'midrule')
        vals=[label,f'{n:,}',str(g),str(u),str(c),str(e),str(d),r['agreed_alerts'],r['target_reached'],str(hit),f'{val:.2f}']
        out.append(vals);lines.append(' & '.join(vals)+' '+chr(92)*2)
    p=D/'manuscript';p.mkdir(exist_ok=True)
    (p/'retention_rows.tex').write_text(chr(92)+'newcommand{'+chr(92)+'RetentionRows}{%'+chr(10)+chr(10).join(lines)+chr(10)+'}'+chr(10),encoding='utf8',newline=chr(10))
    with (p/'Table_2_retention.csv').open('w',encoding='utf8',newline='')as f:
        writer=csv.writer(f,lineterminator=chr(10))
        writer.writerow(['Sample','Proposals','Gaps','Agree','Conflict','None','Checks','Auto_alerts','Alerts_found_in_review','Alerts_selective','Alerts_random_expected'])
        writer.writerows(out)
if __name__=='__main__':generate()
