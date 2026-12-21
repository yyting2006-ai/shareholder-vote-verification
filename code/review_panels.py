"""Exact sampling, review times, workload and fund support. All quantities come from released records."""
from chart_style import *
from pathways import lottery
def limits():
    inputs=read('review_bounds')
    r=inputs.query("split=='mid' and threshold_pct==30").iloc[0]
    g,d,m,conf,k=map(int,[r.gaps,r.required,r.unresolved_alerts,r.conflicts,r.uniform_checks])
    assert (g,d,m,conf,k)==(65,16,3,5,37)
    f=canvas(346);source=[]
    left=48;right=285;w=171
    heading(f,3,334,'a','Coverage of all three alerts')
    heading(f,240,334,'b','Relative time saved')
    a=panel(f,left,203,w,110,'y');b=panel(f,right,203,w,110,'y')
    strip(a);strip(b)
    a.set(xlim=(-2.5,67.5),ylim=(-5,107),xticks=[0,d,k,g],yticks=[0,25,50,75,100])
    a.set_xlabel('Checks available',labelpad=3)
    a.set_ylabel('Probability (%)',labelpad=2)
    src=np.arange(g+1)
    full=np.array([100*math.comb(i,m)/math.comb(g,m)for i in src])
    first=np.array([100*math.comb(min(i,conf),m)/math.comb(conf,m)for i in src])
    assert np.isclose(full[d],100*r.uniform_reach_all_matched)and np.isclose(full[k],100*r.uniform_reach_all_cap)
    a.step(src,first,where='post',color=BLUE,lw=1.65)
    a.plot(src,full,c=AMBER,lw=1.7,ls=(0,(3,1.5)))
    for j in [d,k]:mark(a,j,full[j],AMBER,'s',False,5.)
    a.text(34,84,'Conflicts first',color=BLUE,ha='center',va='center',fontweight='bold',fontsize=11.7)
    a.text(27,56,'Uniform',color=RUST,ha='center',va='center',fontsize=11.7)
    for x in [k,d]:a.text(x-4 if x==k else x,full[x]+13,num(full[x])+'%',ha='center',va='center')
    for x in src:source.append(dict(panel='a',subset='mid',threshold=30,checks=x,random_pct=full[x],targeted_pct=first[x]))
    b.set(xlim=(.5,8.1),ylim=(-31,85),xticks=[1,2,4,6,8],yticks=[-25,0,25,50,75])
    b.set_ylabel('Time saved (%)',labelpad=2);b.set_xlabel('Relative time per check',labelpad=3)
    z=read('review_ratios').query("split=='mid' and threshold_pct==30")
    cross=k*(g-d)/(d*(g-k))
    gain=lambda x:100*(1-d*x/(k*(d*x+(g-d))/g))
    assert np.isclose(cross,r.break_even_ratio)and np.allclose(z.change_pct,gain(z.ratio))
    ix=np.unique(np.r_[np.linspace(.5,8,301),cross,z.ratio]);yy=gain(ix)
    b.fill_between(ix,np.maximum(0,yy),0,color='#D4E9E5',zorder=1)
    b.fill_between(ix,np.minimum(0,yy),0,color='#F7E1CB',zorder=1)
    b.plot(ix,yy,color=INK,lw=1.47,zorder=2);hline(b,0,color=GREY,lw=.75,ls='-')
    vline(b,cross,color=GREY,ls=(0,(3,2)))
    mark(b,cross,0,GREEN,'D',True,5.25)
    b.text(4.4,62,'Break-even',ha='left',va='center',fontsize=11.7)
    b.text(4.4,41,num(cross,2)+'×',ha='left',va='center',fontweight='bold',color=GREEN)
    for x,y in zip(ix,yy):source.append(dict(panel='b',subset='mid',threshold=30,relative_time=x,time_saved_pct=y))
    heading(f,3,150,'c','Alerts under random review')
    heading(f,240,150,'d','Workload reduction (%)')
    a=panel(f,left,43,w,86,'y');strip(a)
    dist,mu,records=lottery()
    a.set(xlim=(-.65,9.65),ylim=(0,41),xticks=np.arange(10),yticks=[0,10,20,30,40])
    a.set_xlabel('Alerts retained',labelpad=3)
    a.set_ylabel('Probability (%)',labelpad=2)
    a.bar(np.arange(10),dist*100,width=.69,color='#76A5BD',edgecolor=DARKBLUE,linewidth=.85,zorder=2)
    vline(a,mu,color=DARKBLUE,lw=1.08,ls=(0,(3,1.5)))
    a.text(4.4,36,'Mean 4.08',fontsize=11.75,color=DARKBLUE,ha='left',va='center')
    a.text(8.79,24.8,'Rule',ha='center',va='center',color=GREEN,fontweight='bold',fontsize=11.65)
    a.annotate('',xy=(9,1.1),xytext=(9,20.2),arrowprops=dict(arrowstyle='-|>',color=GREEN,lw=1.35))
    for x,y in enumerate(dist):source.append(dict(panel='c',subset='pooled',threshold=30,checks=53,retained=x,random_pct=y*100))
    # Four connected workload profiles at the paper's main cutoff. Original cutoff grid in figure data.
    z=inputs.query('threshold_pct==30').set_index('split')
    x0=304
    u=panel(f,x0,43,152,86,'x');strip(u)
    u.set(xlim=(30,72),ylim=(-.5,3.5),xticks=[30,40,50,60,70])
    u.set_yticks(range(3,-1,-1),['Checks','Reports','Tokens','Numbers'])
    horiz(u,4)
    series=[('later','Later',DARKBLUE,'o','-'),('external','Outside',AMBER,'s',(0,(3,1.6))),
            ('reserve','Reserve',GREEN,'^',(0,(1,1.1))),('mid','Mid-cap','#634C80','D',(0,(4,1.8,1.,1.8)))]
    for j,(nm,lab,color,sym,ls) in enumerate(series):
        ys=np.arange(3,-1,-1)+(1.5-j)*.108
        vals=[z.loc[nm,'reduction_pct_'+key]for key in ('checks','reports','tokens','numbers')]
        u.plot(vals,ys,c=color,ms=4.45,mew=1.03,mfc=WHITE if j==1 else color,marker=sym,lw=1.12,ls=ls,zorder=3)
    legend(f,352,10,[line_handle(c,m,l,i!=1,s,4.4)for i,(_,l,c,m,s)in enumerate(series)],4,columnspacing=.6,handlelength=.8,handletextpad=.24,fontsize=11.55)
    for q in inputs.itertuples():
        source.append(dict(panel='d',subset=q.split,threshold=q.threshold_pct,shown=q.threshold_pct==30,
            items_pct=q.reduction_pct_checks,files_pct=q.reduction_pct_reports,text_pct=q.reduction_pct_tokens,digits_pct=q.reduction_pct_numbers))
    datafile(5,source)
    store(f,5,list('abcd'),row=[['a','b'],['c','d']],col=[['a','c']],subject='Exact sampling probabilities and conditional changes in time and workload.')
def funds():
    x=read('fund_contrasts').query("cohort=='both' and metric=='opposes'").set_index(['kind','coverage'])
    u=read('followup_summary').query("year=='overall'").set_index(['indicator','radius'])
    main=x.loc['all','three']
    assert (main.n1,main.n0,main.o1,main.o0)==(47,461,14,14)
    f=canvas(395);data=[]
    heading(f,3,383,'a','Proposals with opposition from at least one fund')
    # Each mark represents one distinct proposal. The counts fix the array sizes.
    for col,(start,numx,numy,title,nb,yes) in enumerate([(5,6,8,'Flagged',int(main.n1),int(main.o1)),(211,42,11,'Other votes',int(main.n0),int(main.o0))]):
        size=6.04
        if col==0:
            x0=12;yy=347
            label(f,68,351,title,w='bold')
            label(f,68,332,f'{yes} of {nb}  ({100*yes/nb:.1f}%)',w='bold',c=BLUE)
            label(f,68,313,'One mark per vote',c=GREY,size=11.65)
        else:
            x0=214;yy=345
            label(f,211,361,title,w='bold')
            label(f,460,361,f'{yes} of {nb}  ({100*yes/nb:.1f}%)',ha='right',w='bold',c=BLUE)
        assert numx*(numy-1)<nb<=numx*numy
        for i in range(nb):
            is_opp=i<yes
            pt=Line2D([(x0+(i%numx)*size)/468],[(yy-i//numx*size)/395],marker='o'if is_opp else 's',
                mfc=BLUE if is_opp else WHITE,mec=DARKBLUE if is_opp else '#96A6AE',ms=4 if is_opp else 3.35,
                mew=.63,transform=f.transFigure,ls='none')
            f.add_artist(pt)
    rule(f,194,282,194,367,LINE)
    rule(f,3,271,465,271)
    heading(f,3,257,'b','Fund votes, subsequent disclosures and dissent')
    rows=[]
    for label0,kind,cover in [('Any fund','all','three'),('Pay votes','PAY','three'),('Shareholder items','SH','three'),
             ('Vanguard','all','Vanguard'),('Fidelity','all','Fidelity'),('iShares','all','iShares')]:
        r=x.loc[kind,cover]
        rows.append((label0,r.o1,r.n1,r.o0,r.n0,r.gap,r.lo,r.hi,'fund'))
    for label0,k,radius in [('Prior proxy','before',500),('Next proxy','after',500),('Narrow search','after',250),
                           ('Wide search','after',1000),('Repeat dissent','future_alert',500)]:
        r=u.loc[k,radius]
        rows.append((label0,r.hits1,r.n1,r.hits0,r.n0,r.gap,r.lo,r.hi,'follow-up'))
    base=42;hp=178
    a=panel(f,253,base,167,hp,'x');strip(a)
    a.set(xlim=(-27,64),ylim=(-.5,10.5),xticks=[-20,0,20,40,60],yticks=[])
    vline(a,0,color=GREY,ls='-',lw=.86)
    for xx,word in [(4,'Outcome'),(148,'Flagged'),(214,'Other'),(337,'Difference (points)'),(445,'Gap')]:
        label(f,xx,235,word,ha='left' if xx==4 else'center',w='bold',size=11.65)
    rule(f,3,226,465,226,GREY)
    for row in [3,6]:
        rule(f,3,base+hp*(11-row)/11,465,base+hp*(11-row)/11,FINE,.79)
    for j,(name,a1,n1,a0,n0,g,lo,hi,part)in enumerate(rows):
        p1=a1/n1;p0=a0/n0;assert abs(p1-p0-g)<1e-7
        yy=base+hp*(10.5-j)/11
        col=BLUE if part=='fund' else GREEN
        label(f,4,yy,name,size=11.7)
        for xx,v in [(148,p1),(214,p0)]:label(f,xx,yy,num(100*v)+'%',ha='center',size=11.6)
        error_point(a,10-j,g*100,lo*100,hi*100,col,'o' if part=='fund' else'D',part=='fund',.15,4.6)
        label(f,445,yy,sign(g*100),ha='center',c=col,w='bold',size=11.62)
        data.append(dict(measure=name,group=part,flagged_hits=nearint(a1),flagged_n=nearint(n1),other_hits=nearint(a0),
            other_n=nearint(n0),flagged_pct=100*p1,other_pct=100*p0,gap_points=100*g,lo=100*lo,hi=100*hi))
    legend(f,97,288,[line_handle(BLUE,'o','Opposed',True,'',5.0),line_handle('#81959F','s','No opposition',False,'',4.5)],2,columnspacing=.78,handlelength=1,handletextpad=.34,fontsize=11.72)
    datafile(8,data)
    store(f,8,subject='Proposal counts, fund opposition, later disclosures and repeat dissent.')
if __name__=='__main__':limits();funds()
