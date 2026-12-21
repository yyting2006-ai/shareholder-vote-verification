"""Matplotlib house style at 6.5 in print width. Coordinates use printer's points."""
from pathlib import Path
import os,sys,itertools,math,json
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt, font_manager
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd
D=Path(__file__).resolve().parents[1]
A=D/'analysis'
FIG=D/'manuscript/figures'
SVG=D/'figures_editable'
QA=D/'qa/figures'
for p in [FIG,SVG,QA]:p.mkdir(exist_ok=True,parents=True)
os.environ.setdefault('SOURCE_DATE_EPOCH','1797552000')
INK='#19272D'
BLUE='#09668A'
GREEN='#006F62'
FOREST='#006554'
GREY='#4E626B'
LINE='#94A6AD'
PALE='#D7D7D7'
WHITE='#FFFFFF'
GROUND='#F6F7F7'
AMBER='#AD5019'
PALEBLUE='#DEEAF3'
SEA='#DFEFEB'
SAND='#FAECD9'
DARKBLUE='#123A57'
RUST='#943B12'
FINE='#C3CFD3'
GRID='#C5CED1'
FAM=[f.name for f in font_manager.fontManager.ttflist]
SERIF=next(n for n in ('Times New Roman','Liberation Serif','DejaVu Serif') if n in FAM)
SANS=next(n for n in ('Arial','Liberation Sans','DejaVu Sans') if n in FAM)
plt.rcParams.update({
    'font.family':SANS,'font.sans-serif':[SANS],'font.serif':[SERIF],
    'font.size':11.85,'axes.labelsize':11.85,'axes.titlesize':12.4,'xtick.labelsize':11.75,
    'ytick.labelsize':11.75,'legend.fontsize':11.75,'axes.spines.top':True,'axes.spines.right':True,
    'axes.linewidth':.56,'xtick.direction':'out','ytick.direction':'out',
    'xtick.major.width':.65,'ytick.major.width':.65,'xtick.major.size':3.0,'ytick.major.size':3.0,
    'xtick.color':INK,'ytick.color':INK,'axes.edgecolor':INK,'axes.labelcolor':INK,'text.color':INK,
    'axes.unicode_minus':True,'legend.frameon':False,'pdf.fonttype':42,'ps.fonttype':42,
    'svg.fonttype':'none','svg.hashsalt':'dissent-filing','savefig.dpi':600,'figure.dpi':144,
    'figure.facecolor':WHITE,'axes.facecolor':GROUND,'lines.linewidth':1.55,'lines.markersize':5.65,
    'axes.axisbelow':True,'grid.linestyle':(0,(1,1.5)),'grid.linewidth':.59,'grid.color':GRID})
def canvas(h):
    return plt.figure(figsize=(6.5,h/72))
def panel(f,x,y,w,h,grid='both'):
    a=f.add_axes([x/468.,y/(f.get_figheight()*72.),w/468.,h/(f.get_figheight()*72.)])
    if grid:a.grid(True,axis=grid)
    return a
def txt(f,x,y,t,**kw):
    return f.text(x/468.,y/(f.get_figheight()*72.),t,ha=kw.pop('ha','left'),va=kw.pop('va','center'),**kw)
def heading(f,x,y,tag,title,**kw):
    return txt(f,x,y,'('+tag+') '+title,fontfamily=SERIF,fontweight='normal',fontstyle='italic',fontsize=13.05,**kw)
def horiz(a,pad=6):
    a.tick_params(axis='y',length=0,pad=pad)
def vline(a,x,**kw):
    a.axvline(x,color=kw.pop('color',INK),lw=kw.pop('lw',.93),linestyle=kw.pop('ls',(0,(4,2.5))),zorder=1,**kw)
def hline(a,x,**kw):
    a.axhline(x,color=kw.pop('color',INK),lw=kw.pop('lw',.93),linestyle=kw.pop('ls',(0,(4,2.5))),zorder=1,**kw)
def line_handle(c,marker,label,fill=True,ls='',size=6):
    return Line2D([],[],marker=marker,linestyle=ls,color=c,label=label,markersize=size,
                  markerfacecolor=c if fill else WHITE,markeredgecolor=c,markeredgewidth=1.25,linewidth=1.5)
def legend(f,x,y,hs,cols=None,**opts):
    defaults=dict(ncol=cols or len(hs),loc='center',columnspacing=1.4,handlelength=1.50,
                  borderaxespad=0.,handletextpad=.42,borderpad=0.,labelspacing=.45)
    defaults.update(opts)
    return f.legend(handles=hs,bbox_to_anchor=(x/468.,y/(f.get_figheight()*72.)),**defaults)
def mark(a,x,y,c,m,fill=True,s=5.8,z=4):
    a.plot([x],[y],ls='none',color=c,marker=m,ms=s,mfc=c if fill else WHITE,mec=c,mew=1.2,zorder=z)
def error_point(a,y,v,lo,hi,c,marker='o',fill=True,d=.075,ms=5.25):
    assert lo-1e-8<=v<=hi+1e-8,(v,lo,hi)
    a.hlines(y,lo,hi,color=c,lw=1.25,zorder=2)
    a.vlines([lo,hi],y-d,y+d,color=c,lw=1.0,zorder=2)
    mark(a,v,y,c,marker,fill,ms)
def store(f,num,labels=None,row=None,col=None,subject=None):
    f.canvas.draw()
    name=f'Figure_{num}' if isinstance(num,int)else num
    renderer=f.canvas.get_renderer()
    texts=[v for v in f.findobj(matplotlib.text.Text)if v.get_visible()and v.get_text().strip()]
    pix=f.bbox
    bounds=[]
    for t in texts:
        bb=t.get_window_extent(renderer)
        if not(bb.xmin>=0 and bb.ymin>=0 and bb.xmax<=pix.xmax and bb.ymax<=pix.ymax):
            raise RuntimeError(('clip',name,t.get_text(),bb,pix))
        if t.get_fontsize()<11.5:raise ValueError((name,t.get_text(),t.get_fontsize()))
        bounds.append([t.get_text(),bb])
    for (at,a),(bt,b) in itertools.combinations(bounds,2):
        x=min(a.xmax,b.xmax)-max(a.xmin,b.xmin)
        y=min(a.ymax,b.ymax)-max(a.ymin,b.ymin)
        # Matplotlib lays out text in display pixels at 144 dpi.
        if x>.5 and y>.5:raise RuntimeError(('overlap',name,at,bt,x,y))
    path=os.getenv('NATURE_FIGURE_SCRIPTS')
    if path and labels:
        if path not in sys.path:sys.path.insert(0,path)
        from audit_panel_alignment import require_matplotlib_panel_alignment
        require_matplotlib_panel_alignment(f,json_out=QA/(name+'_layout.json'),overlay_svg=QA/(name+'_layout.svg'),
            panel_ids=labels,row_groups=row,column_groups=col,strict=True)
    m={'Title':name.replace('_',' '),'Creator':'Matplotlib','Author':None,'CreationDate':None}
    if subject:m['Subject']=subject
    f.savefig(FIG/(name+'.pdf'),format='pdf',metadata=m)
    f.savefig(SVG/(name+'.svg'),format='svg',metadata={'Date':None,'Creator':'Matplotlib'})
    # Self-contained SVGs have no external DTD or remotely resolved resources.
    import re
    path=SVG/(name+'.svg')
    data=re.sub(br'<!DOCTYPE svg PUBLIC[^>]+>\s*',b'',path.read_bytes(),count=1)
    assert b'<!DOCTYPE'not in data and b'<!ENTITY'not in data
    # Preserve native viewBox units in editable lettering. Do not carry identity rotations.
    data=re.sub(br' transform="rotate\(-?0(?:\.0+)? [^"]+\)"', b'', data)
    data=re.sub(br'<text style="([^"]*?)font-size: ([0-9.]+)px; ?',br'<text font-size="\2" style="\1',data)
    assert b'<text font-size="' in data
    path.write_bytes(data)
    if os.getenv('PLOT_PREVIEW'):
        f.savefig(QA/(name+'.png'),dpi=158)
    if os.getenv("P13_PUBFIG_PROOF"):
        from pubfig import save_figure
        where=QA/'pubfig'
        where.mkdir(exist_ok=True,parents=True)
        save_figure(f,where/(name+'.png'),width=165.1,height_mm=25.4*f.get_figheight(),raster_dpi=160,transparent=False,trim=False)
    plt.close(f)
    print('saved',name,flush=True)


def rule(f,x0,y0,x1,y1,clr=FINE,w=.75,ls='-',z=1):
    hh=f.get_figheight()*72.
    f.add_artist(Line2D([x0/468.,x1/468.],[y0/hh,y1/hh],transform=f.transFigure,color=clr,
                        solid_capstyle='butt',linewidth=w,linestyle=ls,zorder=z))
def label(f,x,y,s,ha='left',w='normal',c=INK,size=11.8,**kw):
    return txt(f,x,y,s,ha=ha,fontweight=w,color=c,fontsize=size,**kw)
def strip(a):
    for side in ['right','top']:a.spines[side].set_visible(False)
    a.spines['bottom'].set_color(GREY);a.spines['left'].set_color(GREY)
    a.tick_params(axis='both',pad=3)
def nearint(v):return int(round(float(v)))
def num(v,digits=1):
    return f'{v:.{digits}f}'.replace('-','−')
def sign(v,digits=1):
    return f'{v:+.{digits}f}'.replace('-','−')
def read(k):return pd.read_csv(A/(k+'.csv'),float_precision='round_trip')
def datafile(num,values):
    if not isinstance(values,pd.DataFrame):values=pd.DataFrame(values)
    p=D/'figure_data'
    p.mkdir(exist_ok=True,parents=True)
    values.to_csv(p/f'Figure_{num}.csv',index=False,lineterminator='\n',float_format='%.12g')
GROUPS=[('later','Later'),('external','Outside'),('reserve','Reserve'),('mid','Mid-cap')]
MODELS=[('qwen','Qwen',BLUE,'o','-',True),('phi','Phi',AMBER,'s',(0,(4,2)),False),
        ('llama','Llama',GREEN,'^',(0,(1.5,1.5)),True)]
