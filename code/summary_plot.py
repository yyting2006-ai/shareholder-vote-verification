"""Independent graphical abstract. All points use corporate filings in the mid-cap test."""
from chart_style import *
from matplotlib.patches import FancyArrowPatch
def graphical():
    x=pd.read_csv(A/'set_items.csv',float_precision='round_trip')
    x=x.query("split=='mid' and policy=='set' and cut==.3").set_index('symbol')
    freq=x.state.value_counts()
    n=len(x)
    same=int(freq.invariant)
    gaps=n-int(freq.single)
    checks=int(x.unresolved.sum())
    assert n==377 and checks==freq.conflict+freq['none'] and gaps==same+checks
    names={'ARWR':'Arrowhead','GXO':'GXO','BMRN':'BioMarin','MP':'MP Materials'}
    h=215
    f=canvas(h)
    def rule(x0,y0,x1,y1,col=LINE,lw=.74):
        f.add_artist(Line2D([x0/468,x1/468],[y0/h,y1/h],linewidth=lw,color=col,transform=f.transFigure))
    txt(f,3,201,'When does a vote need a closer look?',fontsize=18.3,fontweight='bold',fontfamily=SERIF)
    txt(f,4,179,f'Executive pay votes at {n} mid-cap companies in 2026',fontsize=12.5)
    rule(3,165,465,165,INK,.8)
    txt(f,4,149,'Two plausible tallies per vote',fontsize=13.1,fontweight='bold',fontfamily=SERIF)
    p=panel(f,79,44,128,87)
    p.set(xlim=(-2,64),ylim=(-.5,3.5))
    p.set_yticks([3,2,1,0],names.values())
    p.set_xticks([0,15,30,45,60],['0','15','30','45','60%'])
    horiz(p,pad=5);vline(p,30)
    for j,(symbol,label)in enumerate(names.items()):
        a=x.loc[symbol];y=3-j;check=a.state=='conflict'
        assert a.candidate_n==2 and a.bound_high<.60
        assert check==(a.bound_low<=.3<a.bound_high) and a.bound_low<=a.dissent<=a.bound_high
        assert check or a.actual==0
        col=BLUE if check else GREEN
        v=[100*a.bound_low,100*a.bound_high]
        p.hlines(y,*v,color=col,lw=1.55)
        for z in v:mark(p,z,y,col,'o'if check else 's',check,5.35)
        txt(f,217,44+87*(y+.5)/4,'Check' if check else 'Routine')
    txt(f,4,8.5,'Flag votes with over 30% opposition to the board.',fontsize=11.78)
    rule(271,19,271,157)
    txt(f,285,149,'Checks to fill the gaps',fontsize=13.1,fontweight='bold',fontfamily=SERIF)
    for loc,num,lab,col in [(323,gaps,'Tallies',INK),(424,checks,'Decisions',BLUE)]:
        txt(f,loc,116,str(num),ha='center',fontsize=29.8,fontweight='bold',color=col)
        txt(f,loc,90,lab,ha='center',fontsize=12)
    f.add_artist(FancyArrowPatch((349/468,116/h),(395/468,116/h),transform=f.transFigure,
                                 arrowstyle='-|>',mutation_scale=13,linewidth=1.55,color=GREY))
    rule(285,75,465,75)
    txt(f,285,60,f'{same} decisions are clear.')
    txt(f,285,42,f'Check the {freq.conflict} conflicts and the')
    txt(f,285,24,f'{freq["none"]} votes with no matching row.')
    store(f,'Graphical_abstract',subject='Computed from filing records with OpenAI Codex assistance.')
if __name__=='__main__':graphical()

