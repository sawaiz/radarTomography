"""Generate dimensioned layout drawings from the same configuration as KiCad."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle,Polygon,Rectangle
import numpy as np
from matplotlib.transforms import Affine2D
cfg=json.loads(Path('cad/parameters.json').read_text())
d=cfg.get('side_mm',cfg['disk_mm']);r=cfg['feed_mm'];pitch=cfg['pitch_mm'];n=cfg['modules']
drill=cfg['probe_drill_mm'];R=cfg['ring_diameter_mm']/2
ink='#16334b';teal='#00786e';copper='#b56a24';light='#edf7f4';dim='#48627a'
plt.rcParams.update({'text.color':ink,'font.family':'DejaVu Sans','svg.fonttype':'none','svg.hashsalt':'ringlab'})
fig=plt.figure(figsize=(14,9))
fig.text(.05,.926,'RingLab   /   Mechanical interfaces',size=23,weight='bold')
fig.text(.05,.88,'All dimensions in mm     •     Reference geometry     •     Do not scale from this sheet',size=11,color=dim)
fig.text(.94,.926,cfg['revision']+'     /     01',ha='right',size=14,weight='bold',color=teal)
def panel(rect,limits):
    a=fig.add_axes(rect);a.set_aspect('equal');a.set_xlim(*limits[:2]);a.set_ylim(*limits[2:]);a.axis('off');return a
def dimline(a,start,end,label,delta=(0,0),angle=0):
    a.annotate('',xy=start,xytext=end,arrowprops=dict(arrowstyle='<->',shrinkA=0,shrinkB=0,color=dim,lw=.9))
    mid=(np.array(start)+np.array(end))/2+delta
    a.text(*mid,label,ha='center',va='center',rotation=angle,fontsize=9,color=dim,bbox=dict(facecolor='white',pad=1.6,edgecolor='none'))
def circle(a,x,y,rad,fc='none',ec=ink):
    a.add_patch(Circle((x,y),rad,ec=ec,fc=fc,lw=1))
def line(a,x,y,ls='-',c=dim):
    a.plot(x,y,ls=ls,color=c,lw=.7)
def note(x,y,text):
    fig.text(x,y,text,fontsize=10,color=dim,linespacing=1.6)
fig.text(.06,.815,'A    Module · copper face',size=13,weight='bold')
a=panel([.03,.095,.266,.685],(-73,73,-149,149))
a.add_patch(Polygon([(-25,-125),(25,-125),(25,-7),(13,-7),(13,7),(25,7),(25,125),(-25,125)],ec=ink,fc=light,lw=1.4))
for x in [-20,20]:
    for y in [-119,119]:circle(a,x,y,1.6,'white')
for j in range(4):
    y=(1.5-j)*pitch
    a.add_patch(Rectangle((-d/2,y-d/2),d,d,fc='#fae3c9',ec=copper))
    circle(a,r,y,.6,ink);circle(a,0,y-r,.6,ink)
    line(a,[-21,41],[y,y],':')
line(a,[0,0],[-123,123],':')
for y in [-125,125]:line(a,[-45,-25],[y,y])
dimline(a,(-42,-125),(-42,125),'250',angle=90)
for x in [-25,25]:line(a,[x,x],[125,140])
dimline(a,(-25,137),(25,137),'50')
dimline(a,(38,.5*pitch),(38,1.5*pitch),f'{pitch:g}',angle=90)
a.text(29,0,'USB-C\n12 × 14',fontsize=9,va='center')
a.text(0,-138,'4 × Ø3.2 at (±20, ±119)',ha='center',fontsize=9)
fig.text(.34,.815,'B    Feed drill centers',size=13,weight='bold')
a=panel([.315,.4,.282,.388],(-23,23,-23,23))
a.add_patch(Rectangle((-d/2,-d/2),d,d,fc='#fae3c9',ec=copper))
for x,y in [(r,0),(0,-r)]:
    circle(a,x,y,.65,'white',teal);circle(a,x,y,drill/2,ink)
line(a,[-19,19],[0,0],':');line(a,[0,0],[-19,19],':')
for x in [0,r]:line(a,[x,x],[1,11])
for y in [0,-r]:line(a,[-11,-1],[y,y])
dimline(a,(0,9),(r,9),f'{r:g}')
dimline(a,(-9,0),(-9,-r),f'{r:g}',angle=90)
dimline(a,(-d/2,19),(d/2,19),f'{d:g}')
a.text(r+1.6,.6,'H',weight='bold');a.text(1,-r-.6,'V',weight='bold')
note(.34,.34,f'Horizontal feed   (+{r:g}, 0)\nVertical feed       (0, −{r:g})\n2 × Ø{drill:g} plated drills per patch')
note(.34,.215,'View from the ring center. X is right and\nZ is up on this sheet. KiCad Y increases\ndownward. Both ports share a DC net.')
fig.text(.62,.815,'C    Ring · top view',size=13,weight='bold')
a=panel([.59,.23,.39,.57],(-480,480,-480,480))
for rad in [R+12,R-3]:circle(a,0,0,rad,'none',dim)
for i in range(n):
    rad=2*np.pi*i/n
    pts=np.array([[-25,R],[25,R], [25,R+1.6],[-25,R+1.6]])
    a.add_patch(Polygon(Affine2D().rotate(-rad).transform(pts),fc=teal,ec=teal,lw=2.3))
dimline(a,(-R,0),(R,0),f'Ø{2*R:g} across board faces')
a.text(0,115,'32 × 11.25°',ha='center',fontsize=11,color=teal)
a.text(0,-110,'+Y at module 1   /   clockwise',ha='center',fontsize=10)
note(.625,.19,'Rail OD 824   ·   Bore 794   ·   Overall height 260\nFacet 78.79   ·   Board 50 × 250 × 1.6')
fig.text(.05,.045,'RINGLAB     /     Experimental array      •      Verify the cable envelope, mounting fit and plated holes before fabrication.',size=10,weight='bold',color=ink)
for ext in ['svg','png']:fig.savefig('docs/drawings/layout.'+ext,dpi=140,metadata={'Date':None} if ext=='svg' else {})
