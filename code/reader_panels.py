"""Comparison of candidate envelopes and within-proposal changes in model performance."""
from chart_style import *
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Polygon
def ambiguity():
    item=read('set_items').query('policy=="set" and cut==.3 and split!="earlier"')
    v=item[item.candidate_n.gt(1)].copy()
    assert v.task.is_unique and len(v)==147
    pair={r['task']:set(tuple(z[:2])for z in r['candidates'])for folder in ('data','mid')for line in
          (D/folder/'candidate_pairs.jsonl').read_text(encoding='utf8').splitlines()if (r:=json.loads(line))}
    examples=[
      [('ANET-2025-05-30-PAY','Arista 2025'),('MRNA-2026-05-06-PAY','Moderna 2026'),
       ('ISRG-2025-05-01-SH05','Intuitive 2025'),('QCOM-2026-03-17-PAY','Qualcomm 2026')],
      [('CVS-2025-05-15-SH04','CVS 2025'),('CVS-2026-05-14-SH05','CVS 2026')],
      [('TMUS-2026-06-16-PAY','T-Mobile 2026'),('BMRN-2026-06-02-PAY','BioMarin 2026')]]
    v['decision']=np.where(v.bound_low>.3,'Flag',np.where(v.bound_high<=.3,'No flag','Check'))
    assert (v.decision.eq('Check')==v.state.eq('conflict')).all()
    assert v.groupby('decision').size().to_dict()=={'Check':22,'Flag':2,'No flag':123}
    v=v.set_index('task');v['example']='';v['other']=np.nan
    f=canvas(274)
    heading(f,3,262,'a','Range of dissent rates')
    heading(f,249,262,'b','Alternative matches')
    a=panel(f,49,46,186,186,None)
    a.set(xlim=(-3.5,103.5),ylim=(-3.5,103.5),xticks=[0,30,60,100],yticks=[0,30,60,100])
    for k in ['top','right']:a.spines[k].set_visible(False)
    a.set_ylabel('Highest dissent (%)',labelpad=3);a.set_xlabel('Lowest dissent (%)',labelpad=4)
    # A maximum must be at least as large as a minimum. Mask only the infeasible half-plane.
    for k in [0,30,60,100]:
        a.plot([k,k],[k,103.5],c=GRID,ls=(0,(1,1.5)),lw=.63,zorder=1)
        a.plot([-3.5,k],[k,k],c=GRID,ls=(0,(1,1.5)),lw=.63,zorder=1)
    a.add_patch(Polygon([(0,0),(103.5,0),(103.5,103.5)],fc=WHITE,ec='none',zorder=1.85))
    a.plot([0,100],[0,100],lw=.74,c=LINE,zorder=2)
    for x,y in [([0,30],[30,30]),([30,30],[30,100])]:
        a.plot(x,y,lw=1.03,color=GREY,ls=(0,(4,2.2)),zorder=2.05)
    work=[('Check',AMBER,'^',True,4.55),('Flag',BLUE,'D',False,6.4),('No flag',GREEN,'o',False,3.92)]
    for act,c,m,fill,sz in work:
        pts=v.loc[v.decision==act]
        a.scatter(100*pts.bound_low,100*pts.bound_high,s=sz**2,marker=m,
                   facecolors=c if fill else 'none',edgecolors=c,linewidths=.96,alpha=.88,zorder=3)
    a.text(15.2,70.9,'Check\n(22)',color=RUST,ha='center',va='center',fontweight='bold',fontsize=11.75)
    a.text(74.55,92.45,'Flag  (2)',ha='center',va='center',color=BLUE,fontsize=11.8,fontweight='bold')
    a.annotate('No flag  (123)',xy=(14.8,12),xytext=(65,18.5),ha='center',va='center',color=GREEN,
               arrowprops=dict(arrowstyle='->',color=GREEN,lw=.9,shrinkA=2,shrinkB=1.3),fontsize=11.75,fontweight='bold')
    for xx,title in [(251,'Proposal'),(386,'Target'),(440,'Other')]:
        label(f,xx,239,title,ha='left' if xx==251 else 'center',w='bold')
    rule(f,249,228,465,228,GREY,.85)
    yy=215
    for j,rows in enumerate(examples):
        act,c,m,fill,sz=work[j]
        f.add_artist(Line2D([(256)/468],[yy/274],marker=m,ls='none',mew=1.28,mec=c,mfc=c if fill else WHITE,ms=6.2,transform=f.transFigure))
        label(f,267,yy,['Verification required','Follow-up','No follow-up'][j],w='bold',c=RUST if j==0 else c)
        yy-=18
        for uid,name in rows:
            r=v.loc[uid]
            assert r.decision==act and r.includes_truth==1 and len(pair[uid])==r.candidate_n==2
            two=pair[uid]-{(r.F,r.A)}
            assert len(two)==1
            vf,va=two.pop();other=(va if r.rec=='FOR'else vf)/(vf+va)
            assert np.allclose([r.bound_low,r.bound_high],sorted([other,r.dissent]))
            v.at[uid,'example']=name;v.at[uid,'other']=other
            label(f,251,yy,name)
            for xx,val in [(386,100*r.dissent),(440,100*other)]:label(f,xx,yy,f'{val:.1f}%',ha='center')
            yy-=17.5
        if j<2:rule(f,249,yy+8.5,465,yy+8.5);yy-=9
    rule(f,249,yy+6.5,465,yy+6.5,GREY,.85)
    datafile(2,v.reset_index()[['task','split','candidate_n','bound_low','bound_high','decision','example','dissent','other']])
    store(f,2,subject='All 147 sets with competing counts. The set extrema are not confidence limits.')
def extraction():
    r0=read('field_rates').query('subset=="all"').set_index(['model','arm','metric'])
    r1=read('counter_intervals').query('condition=="flip"').set_index(['model','arm','field'])
    names=[k[0]for k in MODELS]
    f=canvas(305)
    heading(f,3,293,'a','Isolated row relative to full passage')
    label(f,371,287,'Decision',ha='center',c=RUST,w='bold')
    label(f,438,287,'Tally',ha='center',c=BLUE,w='bold')
    a=panel(f,56,195,275,82,'x')
    strip(a)
    a.set(xlim=(-37,68),ylim=(-.48,2.48),xticks=[-30,-15,0,15,30,45,60])
    a.set_yticks([2,1,0],[k[1]for k in MODELS]);horiz(a,5)
    vline(a,0,color=INK,lw=.94,ls='-')
    a.set_xlabel('Change in percentage points',labelpad=2)
    source=[];grid=np.zeros((3,8))
    for j,model in enumerate(names):
        y=2-j
        for k,(metric,col,m) in enumerate([('correct_alert',AMBER,'D'),('exact',BLUE,'o')]):
            row=r0.loc[model,'focus_minus_full',metric]
            val=100*row.value
            assert (val<0)==(k==0)
            a.hlines(y,0,val,lw=5.0,color='#E9CCBA' if k==0 else '#BFDAEA',zorder=1.4)
            error_point(a,y,val,row.lo*100,row.hi*100,col,m,True,.123,5.65)
            label(f,[371,438][k],195+(y+.48)/2.96*82,sign(val),ha='center',w='bold',c=[RUST,BLUE][k])
            source.append(dict(panel='a',model=model,metric=metric,input='row_minus_passage',n=row.n,
                  estimate_pct_or_points=val,lo=100*row.lo,hi=100*row.hi))
        for ix,key in enumerate(['exact','correct_alert','alert_pair','alert_pair_recount']):
            for h,arm in enumerate(['full','focus']):
                if ix<2:
                    row=r0.loc[model,arm,key];val=row.value
                    assert row.n==1059
                else:
                    row=r1.loc[model,arm,key];val=row['mean']
                grid[j,ix*2+h]=100*val
                source.append(dict(panel='b',model=model,metric=key,input=arm,n=1059,estimate_pct_or_points=100*val,
                    lo=100*row.lo,hi=100*row.hi))
            if ix<2:assert np.isclose(grid[j,2*ix+1]-grid[j,2*ix],100*r0.loc[(model,'focus_minus_full',key)].value)
    heading(f,3,141,'b','Accuracy by input and task (%)')
    x0=55;cell=51
    for i,s in enumerate(['Actual recommendation','Both recommendations']):
        label(f,x0+102+i*204,118,s,ha='center',w='bold',c=DARKBLUE)
        rule(f,x0+3+i*204,108,x0+201+i*204,108,GREY)
    for i,s in enumerate(['Tally','Decision','Direct','Recount']):
        label(f,x0+cell*(2*i+1),97,s,ha='center',w='bold',size=11.75)
    for j in range(8):
        label(f,x0+(j+.5)*cell,79,['Full','Row'][j%2],ha='center',c=GREY,size=11.75)
    a2=panel(f,x0,3,8*cell,65,None);a2.set_axis_off()
    cmap=LinearSegmentedColormap.from_list('rates',['#F2F5F7','#DDEBF1','#9FC4D7','#477D9C','#134466'])
    a2.pcolormesh(np.arange(9),np.arange(4),grid,cmap=cmap,vmin=0,vmax=100,edgecolors='white',linewidth=1.1)
    a2.set_xlim(0,8);a2.set_ylim(3,0)
    for j,model in enumerate(names):
        label(f,48,68-(j+.5)*65/3,MODELS[j][1],ha='right')
        for i,val in enumerate(grid[j]):
            rgba=cmap(val/100);c=WHITE if val>72.6 else INK
            a2.text(i+.5,j+.5,num(val),ha='center',va='center',fontsize=11.85,color=c)
    for i in (2,4,6):
        a2.axvline(i,color=WHITE,lw=3 if i==4 else 1.55)
    datafile(6,source)
    store(f,6,subject='Paired target row contrasts with issuer uncertainty and conditional correct rates.')
if __name__=='__main__':ambiguity();extraction()
