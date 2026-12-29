"""Render matched Chimera detector data beside independently repeated openEMS sections."""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable
from matplotlib.patches import Polygon
from xml.etree.ElementTree import Element
import h5py
from field_sections import CASES, work
from native import add_torso
from sweep import base

out=Path('results/tomography/phase_ring')
data=np.load(out/'detector_snapshot.npz')
fg='#edf4fc'; muted='#a9c0d7'; bg='#09121e'; cyan='#5de5de'
plt.rcParams.update({'font.family':'DejaVu Sans','text.color':fg,'axes.labelcolor':muted,
    'xtick.color':muted,'ytick.color':muted,'axes.edgecolor':'#375067','axes.facecolor':bg,
    'figure.facecolor':bg,'font.size':10})
root=Element('Properties')
add_torso(root,np.load(base/'materials.npz'),'low')
shapes=[]
colors=['#142333','#edc3a6','#e8b771','#984f47','#479dba','#c84c62','#a12743','#eee0c5',
        '#c8b395','#efd097','#b98dcc','#f6c4df','#c18db8','#a96147','#76b3a3','#cb8491','#6e999f']
for i,mat in enumerate(root):
    for poly in mat.findall('.//LinPoly'):
        z=float(poly.get('Elevation'))
        xy=np.array([[float(v.get('X1')),float(v.get('X2'))] for v in poly])
        shapes.append((int(poly.get('Priority')),i,z,z+float(poly.get('Length')),xy))
shapes.sort(key=lambda v:v[0])

def read_section(case,plane):
    tx,pol,empty=case
    p=work/f'{tx}{pol}_{int(empty)}'
    assert 'end-criteria' in (p/'run.log').read_text()
    with h5py.File(p/(plane+'.h5')) as f:
        d=f['FieldData/FD/f0']
        assert d.attrs['frequency']==2437e6
        x,y=[f['Mesh/'+a][:]*1000 for a in 'xyz' if len(f['Mesh/'+a])>1]
        v=np.linalg.norm(d[:].squeeze(),axis=0).T
        assert v.shape==(len(y),len(x)) and np.isfinite(v).all()
        return x,y,v

def decibels(v):return 20*np.log10(np.maximum(v,1e-12))
def bar(fig,rect,cm,norm,label,ticks):
    c=fig.colorbar(ScalarMappable(norm=norm,cmap=cm),cax=fig.add_axes(rect),orientation='horizontal',ticks=ticks)
    c.outline.set_visible(False)
    c.ax.tick_params(labelsize=9)
    c.set_label(label,fontsize=10,labelpad=5)
def render(idx,case):
    tx,pol,empty=case
    key=str(tx)+pol
    k=[''.join(x) for x in data['keys']].index(key)
    fi=np.where(np.isclose(data['freq'],2.437))[0].item()
    e,s,delta=data['fields'][k,:,fi].astype(complex)
    field=e if empty else e+s
    ids=np.delete(np.arange(256),tx)
    nodes=data['nodes']; pos=nodes[tx]
    m=np.linalg.norm(field,axis=1)
    db=decibels(m/np.mean(np.linalg.norm(e,axis=1)**2)**.5)
    peak=ids[m.argmax()]
    title=['Empty cylinder','Through the chest','Oblique illumination','Elevated illumination'][idx]
    sub=['Baseline without tissue','Same source as the baseline','Vertical polarization, off the central axes','Horizontal polarization, elevated source'][idx]
    fig=plt.figure(figsize=(15,8.4))
    def label(x,y,t,size=11,col=fg,bold=False):
        fig.text(x,y,t,color=col,fontsize=size,weight='bold' if bold else 'normal')
    label(.044,.935,f'OPENEMS    /    32 × 8 CYLINDER     •     2.437 GHz                                      {idx+1:02}   /   04',11,cyan,True)
    label(.044,.865,title,28,fg,True)
    label(.045,.818,sub,13,muted)
    label(.704,.89,f'TX {tx}   /   {pol}     •     255 receivers',15,fg,True)
    label(.704,.846,'Source XYZ   '+',  '.join(f'{q:+.0f}' for q in pos)+' mm',11,muted)
    label(.046,.743,'01   Axial electric field',13,fg,True)
    label(.388,.743,'02   Detector cylinder',13,fg,True)
    label(.703,.743,'03   Unwrapped receivers',13,fg,True)
    ax=fig.add_axes([.042,.206,.303,.509])
    x,y,v=read_section(case,'axial')
    norm=Normalize(-45,15)
    ax.pcolormesh(x,y,decibels(v/reference),shading='gouraud',cmap='inferno',norm=norm,rasterized=True)
    if not empty:
        for _,i,z0,z1,xy in shapes:
            if z0<=0<z1:
                ax.add_patch(Polygon(xy,fill=False,edgecolor='white',alpha=.65,lw=.65))
    ax.set_aspect('equal');ax.set(xlim=(-360,360),ylim=(-360,360),xticks=[-300,0,300],yticks=[-300,0,300],xlabel='x  (mm)',ylabel='y  (mm)')
    ax.scatter(*pos[:2],s=110,color=cyan,edgecolor=bg,marker='*',zorder=5)
    bar(fig,[.05,.127,.287,.015],'inferno',norm,'|E| relative to empty central field  (dB)',[-45,-35,-25,-15,-5,5,15])
    ax=fig.add_axes([.319,.168,.427,.59],projection='3d',computed_zorder=False)
    ax.set_proj_type('ortho');ax.view_init(28,-62)
    ax.set_box_aspect((1,1,.63),zoom=1.23)
    ax.set(xlim=(-360,360),ylim=(-360,360),zlim=(-220,220));ax.set_axis_off()
    cm='turbo';sn=Normalize(-35,15)
    behind=(.47*nodes[ids,0]-.883*nodes[ids,1])<0
    for row in range(8):
        pts=nodes[np.r_[np.arange(32)+row*32,row*32]]
        ax.plot(*pts.T,lw=.6,c='#8baccb',alpha=.35,zorder=1)
    for j in range(0,32,4):
        ax.plot(*nodes[j::32].T,lw=.6,c='#8baccb',alpha=.26,zorder=1)
    for mask,depth in [(behind,2),(~behind,5)]:
        ax.scatter(*nodes[ids[mask]].T,c=db[mask],s=28,cmap=cm,norm=sn,edgecolors=bg,linewidths=.4,depthshade=False,zorder=depth)
    if not empty:
        # Cut away the top half of the outer cylinder at z=0.
        from mpl_toolkits.mplot3d.art3d import Poly3DCollection
        for priority,i,z0,z1,xy in shapes:
            if z0<=0<z1:
                if priority==1:
                    side=[[(a,b,-200),(c,d,-200),(c,d,0),(a,b,0)] for (a,b),(c,d) in zip(xy,np.roll(xy,1,axis=0))]
                    ax.add_collection3d(Poly3DCollection(side,facecolors='#815f59',alpha=.6,edgecolors='none',zorder=3))
                ax.add_collection3d(Poly3DCollection([np.c_[xy,np.zeros(len(xy))]],facecolors=colors[i],edgecolors=bg,linewidths=.3,zorder=4+priority*.01))
    ax.scatter(*pos,marker='*',s=280,c=cyan,edgecolors='white',linewidths=1,zorder=8)
    label(.373,.206,'★  TX location      •      dots = H/V detector norm',10,cyan)
    label(.373,.168,'Empty reference' if empty else 'Cutaway at z = 0 mm    /    tissue colors show geometry',10,muted)
    label(.373,.115,f'Peak RX {peak}    {db.max():+.1f} dB      /      Minimum   {db.min():+.1f} dB',11,fg,True)
    r=fig.add_axes([.714,.48,.252,.205])
    r.scatter(ids%32,ids//32,c=db,cmap=cm,norm=sn,s=61,marker='s',linewidths=0)
    r.scatter(tx%32,tx//32,c=cyan,s=95,marker='*',edgecolors='white',linewidths=.6)
    r.set(xticks=[0,8,16,24,31],yticks=[0,3,7],xlim=(-.8,31.8),ylim=(-.7,7.7),ylabel='Row',xlabel='Site around ring')
    bar(fig,[.715,.331,.247,.016],cm,sn,'H/V norm vs empty RMS  (dB)',[-35,-25,-15,-5,5,15])
    label(.708,.211,'Vertical section',11,fg,True)
    x,z,v=read_section(case,'vertical')
    vs=fig.add_axes([.708,.065,.25,.13])
    vs.pcolormesh(x,z,decibels(v/reference),shading='gouraud',cmap='inferno',norm=norm)
    vs.set_axis_off()
    label(.867,.211,'y = 0' if abs(pos[0])>abs(pos[1]) else 'x = 0',10,muted)
    label(.044,.016,'Left and lower right   /   local openEMS slices, shared scale, star projected onto z = 0.      Cylinder and grid   /   Chimera probes, empty reference per TX.',9,muted)
    fig.savefig(out/f'view_{idx+1}_{key}.png',dpi=145)
    plt.close(fig)
if __name__=='__main__':
    x,y,v=read_section(CASES[0],'axial')
    reference=v[np.argmin(abs(y)),np.argmin(abs(x))]

def compare():
    fig,axes=plt.subplots(2,2,figsize=(10.6,10.4))
    fig.subplots_adjust(left=.05,right=.95,top=.85,bottom=.116,hspace=.23,wspace=.09)
    fig.text(.057,.936,'Wavefronts around a thorax',fontsize=24,weight='bold')
    fig.text(.058,.898,'2.437 GHz    /    openEMS axial sections at z = 0 mm    /    dots show all 255 receivers projected onto the plane',fontsize=10,color=muted)
    for ax,(tx,pol,empty),name in zip(axes.flat,CASES,['Empty cylinder','Torso at the same drive','Oblique source','Elevated source']):
        key=str(tx)+pol
        k=[''.join(x) for x in data['keys']].index(key)
        e,s,_=data['fields'][k,:,6]
        level=decibels(np.linalg.norm(e if empty else e+s,axis=1)/np.mean(np.linalg.norm(e,axis=1)**2)**.5)
        with h5py.File(work/f'{key}_{int(empty)}'/'axial.h5') as f:
            x,y=[f['Mesh/'+a][:]*1000 for a in 'xy']
            # Horizontal drive points along -Y for 128 and -X for 216.
            comp={128:1,124:2,216:0}[tx]
            signal=f['FieldData/FD/f0'][comp,:,:,0].real.T*(1 if pol=='V' else -1)
        mesh=ax.pcolormesh(x,y,signal/reference,cmap='RdBu_r',vmin=-1.5,vmax=1.5,shading='gouraud')
        mesh.set_clip_path(plt.Circle((0,0),360,transform=ax.transData))
        if not empty:
            for _,i,z0,z1,xy in shapes:
                if z0<=0<z1:
                    ax.add_patch(Polygon(xy,fill=False,edgecolor='#193142',alpha=.66,lw=.65))
        xy=data['nodes'][:,:2].copy()
        # Separate the eight rows radially in the perimeter key only.
        radius=382+np.arange(256)//32*10
        xy=xy/np.linalg.norm(xy,axis=1)[:,None]*radius[:,None]
        ax.scatter(*np.delete(xy,tx,axis=0).T,c=level,cmap='viridis',s=6,vmin=-35,vmax=15,linewidths=0)
        ax.scatter(*xy[tx],s=110,marker='*',c=cyan,edgecolor='white',lw=.6)
        ax.set(aspect='equal',xlim=(-470,470),ylim=(-470,470))
        ax.axis('off')
        ax.set_title(f'{name}    /    TX {key}',loc='center',fontsize=12,weight='bold',pad=5)
    bar(fig,[.106,.074,.315,.014],'RdBu_r',Normalize(-1.5,1.5),'Signed E along drive / empty center magnitude',[-1.5,0,1.5])
    bar(fig,[.58,.074,.315,.014],'viridis',Normalize(-35,15),'Chimera receiver magnitude vs empty RMS (dB)',[-35,-25,-15,-5,5,15])
    fig.text(.5,.009,'Local field replay at fixed phase. Perimeter dots are offset by row for visibility. The star marks the transmitter.',ha='center',fontsize=9,color=muted)
    fig.savefig(out/'wavefronts.png',dpi=155)
    plt.close(fig)

if __name__=='__main__':
    for i,c in enumerate(CASES):
        render(i,c)
    compare()
