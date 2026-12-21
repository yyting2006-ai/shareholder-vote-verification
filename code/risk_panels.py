"""Additional panels built from the archived score, workload and policy tables."""
from chart_style import *
from matplotlib.patches import Rectangle
def ranking():
    c=read('curves').query("queue=='risk' and cap<=.25")
    fitted=read('review_refit').set_index(['model','screen'])
    src=[]
    groups=[('direct','Direct decision'),('reported','Recount'),('literal','Pair in text'),
            ('agreed','Header match'),('rescue','Header first'),('union','Unique first')]
    f=canvas(356)
    heading(f,3,345,'a','Loss by review capacity')
    legend(f,333,345,[line_handle(AMBER,'D','Direct',True,'-',4.8),
                 line_handle(BLUE,'o','Recount',False,(0,(4,2)),5.0)])
    heading(f,3,174,'b','Savings from ranked review at 10% capacity')
    up=[111,230,349];wid=111
    for j,(model,nm,*_)in enumerate(MODELS):
        x=up[j]
        label(f,x+wid/2,319,nm,ha='center',w='bold',size=12.35)
        a=panel(f,x,212,wid,92,'y');strip(a)
        a.set(xlim=(-1.3,26.3),xticks=[0,10,20,25],ylim=(-4,82),yticks=[0,20,40,60,80])
        if j:a.set_yticklabels([])
        vline(a,10,color=GREY)
        for k,key in enumerate(['direct','reported']):
            sub=c.loc[(c.model==model)&(c.policy==key)].sort_values('cap')
            assert len(sub)==7 and (sub.n==375).all()
            color,marker,ls=[(AMBER,'D','-'),(BLUE,'o',(0,(4,2)))][k]
            a.plot(100*sub.cap,sub.loss100,color=color,ls=ls,marker=marker,ms=4.95 if k else 4.6,
                mfc=WHITE if k else color,mec=color,mew=1.02,lw=1.44)
            for q in sub.itertuples():
                src.append(dict(panel='a',model=model,screen=key,n=375,cap_pct=100*q.cap,checks=q.reviews,metric='loss100',estimate=q.loss100))
        b=panel(f,x,43,wid,104,'x');strip(b)
        b.set(ylim=(-.53,5.53),xlim=(-6,48),xticks=[0,20,40])
        b.set_yticks(range(5,-1,-1),[n for _,n in groups] if j==0 else ['']*6)
        horiz(b,6);vline(b,0,color=GREY,ls='-')
        for pos in [1.5,3.5]:b.axhline(pos,color=FINE,lw=.69,zorder=1)
        for i,(key,lab)in enumerate(groups):
            r=fitted.loc[model,key]
            assert r.retained==10000 and -6<r.joint_refit_lo<=r.point<=r.joint_refit_hi<48
            error_point(b,5-i,r.point,r.joint_refit_lo,r.joint_refit_hi,
                        [AMBER,BLUE,INK,INK,GREEN,GREEN][i],['D','o','s','s','^','^'][i],i!=1,.136,4.4)
            src.append(dict(panel='b',model=model,screen=key,n=375,cap_pct=10,checks=37,metric='uniform_minus_ranked',
                    estimate=r.point,lo_refit=r.joint_refit_lo,hi_refit=r.joint_refit_hi,lo_fixed=r.original_lo,hi_fixed=r.original_hi))
    # Lower axes share the same left and right edges as the model curves above them.
    for i,nm in enumerate(['Qwen','Phi','Llama']):label(f,up[i]+wid/2,158,nm,ha='center',w='bold',size=11.75)
    label(f,42,272,'Loss per',ha='center',c=GREY)
    label(f,42,255,'100 votes',ha='center',c=GREY)
    label(f,42,202,'Cap (%)',ha='center',w='bold',c=INK)
    label(f,284,10,'Uniform minus ranked loss per 100 proposals',ha='center')
    datafile(7,src)
    store(f,7,list('abcdef'),row=[list('ace'),list('bdf')],col=[list('ab'),list('cd'),list('ef')],subject='Cost curves and paired re-estimated ranking contrasts in 375 later proposals.')
def stripes(a,x0,x1,y0,y1,c,order,gap=8):
    """Diagonal hatching as bounded vector strokes, even in readers that ignore clipping."""
    (left,bot),(right,top)=a.transData.transform([(x0,y0),(x1,y1)])*(72/a.figure.dpi)
    w=right-left
    h=top-bot
    def place(xx,yy):
        return x0+(x1-x0)*xx/w,y0+(y1-y0)*yy/h
    for start in np.arange(-h+gap*.54,w-.6,gap):
        p=place(max(start,0.),max(-start,0.))
        q=place(min(start+h,w),min(h,w-start))
        a.plot([p[0],q[0]],[p[1],q[1]],lw=.88,c=c,solid_capstyle='butt',zorder=order)
def budgets():
    r=read('review_pooled').set_index('sample')
    ci=read('set_ci').query("metric=='fraction_checks_saved'").set_index('split')
    ss=read('set_summaries').query("cut==.3 and group=='all'").set_index(['split','policy'])
    cost=read('review_path').query("split=='mid' and cap==.10").set_index('path')
    f=canvas(309)
    src=[]
    heading(f,3,297,'a','Checks for decisions and counts')
    heading(f,258,297,'b','Reduction in checks (%)')
    a=panel(f,57,182,180,91,None); strip(a)
    b=panel(f,258,182,153,91,'x');strip(b)
    a.set(ylim=(-.5,3.5),xlim=(0,74),xticks=[0,20,40,60])
    a.set_yticks(range(3,-1,-1),[n for _,n in GROUPS]);horiz(a)
    b.set(ylim=(-.5,3.5),xlim=(0,100),xticks=[0,25,50,75,100])
    b.set_yticks(range(3,-1,-1),['']*4);horiz(b)
    for j,(s,nm)in enumerate(GROUPS):
        z=3-j;row=r.loc[s];p=ci.loc[s]
        n=int(row.gaps);d=int(row.checks)
        assert d==row.remaining==ss.loc[(s,'set'),'unknown'] and n==ss.loc[(s,'unique'),'unknown']
        assert np.isclose(100*(n-d)/n,p.value)
        for xg in (20,40,60):
            if n<xg<n+7:
                for y0,y1 in [(z-.5,z-.337),(z+.337,z+.5)]:a.plot([xg,xg],[y0,y1],lw=.63,c=GRID,ls=(0,(1,1.5)),zorder=1)
            elif xg<=n:
                for y0,y1 in [(z-.5,z-.295),(z+.295,z+.5)]:a.plot([xg,xg],[y0,y1],lw=.63,c=GRID,ls=(0,(1,1.5)),zorder=1)
            else:a.plot([xg,xg],[z-.5,z+.5],lw=.63,c=GRID,ls=(0,(1,1.5)),zorder=1)
        a.barh(z,d,height=.59,fc=BLUE,ec=DARKBLUE,lw=.6,zorder=3)
        a.barh(z,n-d,left=d,height=.59,fc='#DDE6EA',ec='#8BA4B0',lw=.64,zorder=2)
        stripes(a,d,n,z-.295,z+.295,'#8BA4B0',2.1)
        a.text(n+1.25,z,str(n),ha='left',va='center',color=GREY,fontsize=11.75)
        a.text(.5*d,z,str(d),ha='center',va='center',color=WHITE,fontsize=11.75,fontweight='bold',zorder=5)
        error_point(b,z,p.value,p.lo,p.hi,BLUE,'D',True,.119,5.8)
        label(f,438.5,182+(z+.5)/4*91,num(p.value),ha='center',w='bold')
        src.append(dict(panel='a_b',sample=s,n=row.n,tally_checks=n,decision_checks=d,omitted=n-d,
                        saved_pct=p.value,lo=p.lo,hi=p.hi))
    # Legend text at the top of the plotting region is carried by the caption.
    rule(f,3,154,465,154)
    heading(f,3,140,'c','Components of loss in the mid-cap sample')
    label(f,461,140,'Per 100 votes',ha='right',c=GREY)
    a=panel(f,43,43,417,81,'y');strip(a)
    a.set(xticks=[0,1,2,3,4],xlim=(-.55,4.55),ylim=(0,3.80),yticks=[0,1,2,3])
    a.set_xticklabels(['']*5);a.tick_params(axis='x',length=0)
    raw=cost.loc['uniform'];rank=cost.loc['priority'];end=cost.loc['release']
    assert rank.reviews==raw.reviews==37 and end.reviews==16
    loss=[raw.loss100,rank.loss100,end.loss100]
    assert [num(x,2)for x in loss]==['2.96','1.25','0.69']
    points=[(0,loss[0]),(loss[1],loss[0]),(0,loss[1]),(loss[2],loss[1]),(0,loss[2])]
    for i,v in enumerate([loss[0],loss[1],loss[1],loss[2]]):
        a.hlines(v,i+.265,i+1-.265,lw=.94,color=GREY,ls=(0,(3,1.65)),zorder=3)
    words=[('Random','37 checks'),('Change','order'),('Targeted','37 checks'),('Stop after','16 checks'),('Targeted','16 checks')]
    for i,(lo,hi)in enumerate(points):
        delta=i in (1,3)
        color=GREEN if delta else (GREY if i==0 else BLUE)
        a.bar(i,hi-lo,bottom=lo,width=.53,fc='#D9EEE9'if delta else color,ec=color,linewidth=.92,zorder=2.8)
        if delta:stripes(a,i-.265,i+.265,lo,hi,GREEN,2.9)
        a.text(i,hi+(.46 if i==4 else .16),('−'if delta else '')+num(hi-lo,2),ha='center',va='bottom',fontsize=11.85,
               color=color if delta else INK,fontweight='bold')
        for j,s in enumerate(words[i]):label(f,43+417*(i+.55)/5.1,27-j*15,s,ha='center',c=color if delta else INK,w='bold'if j==0 and not delta else'normal',size=11.7)
        src.append(dict(panel='c',sample='mid',n=377,step=' '.join(words[i]),base=lo,top=hi,
                   displayed_increment=(lo-hi)if delta else hi))
    datafile(3,src)
    store(f,3,['a','b','c'],row=[['a','b']],subject='Workload reduction and two components of loss improvement. Differences computed before rounding.')
if __name__=='__main__':ranking();budgets()
