"""Compare both time windows, with the same scale for attenuation across runs."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse,Circle
from compare_night import OUT

plt.rcParams.update({'font.family':'DejaVu Sans','text.color':'#18354c','axes.titleweight':'bold'})
a,b=[np.load(OUT/name/'density.npz') for name in ('short','long')]
names=['transmission','interference','in_plane','cross_only','reflection']
limits={k:max(a[k].max(),b[k].max()) for k in names}
cap=max(limits[k] for k in names[:-1])
ref=a['conductivity']/a['conductivity'].max()
old,new=a['transmission']/cap,b['transmission']/cap
delta=new-old


def viewer():
    labels=['Short • Transmission','Long • Transmission','Torso reference']
    notes=['4.28 ns · 2,688 opposite links','13.06 ns · 2,688 opposite links','Simulated conductivity · S/m']
    volumes=[old,new,ref]
    for key,label,note in zip(names[1:],['Interference','Same level','Cross-level','Reflection'],
                               ['2,688 synthetic pairs','352 links','2,336 links','2,656 same-side links']):
        for tag,ns,d in [('Short','4.28',a),('Long','13.06',b)]:
            labels.append(f'{tag} • {label}')
            notes.append(f'{ns} ns · {note}')
            volumes.append(d[key]/(limits[key] if key=='reflection' else cap))
    data=np.rint(np.array(volumes)*255).astype('u1').reshape(len(labels),-1).tolist()
    palette=np.rint(plt.get_cmap('magma')(np.linspace(0,1,256))[:,:3]*255).astype(int)
    doc=Path(__file__).with_name('density_view.html').read_text()
    doc=doc.replace('Inside the simulated ring','32 transmitters • two time windows')
    doc=doc.replace('let panels=[2,3,4]','let panels=[0,1,2]').replace('sel.selectedIndex=i+2','sel.selectedIndex=i')
    start=doc.index('const descriptions=')
    doc=doc[:start]+'const descriptions='+json.dumps(notes)+';\n'+doc[doc.index('let panels=',start):]
    for token,value in [('__FIELDS__',data),('__LABELS__',labels),('__PALETTE__',palette.tolist())]:
        doc=doc.replace(token,json.dumps(value,separators=(',',':')))
    (OUT/'density.html').write_text(doc)


def slices():
    fig,axes=plt.subplots(3,4,figsize=(12,10))
    fig.subplots_adjust(left=.08,right=.96,top=.81,bottom=.11,wspace=.08,hspace=.095)
    fig.text(.06,.94,'What changes when the receiver listens longer?',size=21,weight='bold')
    fig.text(.06,.895,'32 matched transmitters   /   8 levels   /   13 frequencies   /   H → H   /   positions in mm',size=12)
    bound=np.max(abs(delta))
    for col,(volume,title) in enumerate(zip([ref,old,new,delta],['Phantom reference','4.28 ns','13.06 ns','Long − short'])):
        planes=[volume[:,:,7],volume[:,10,:],volume[10,:,:]]
        for row,plane in enumerate(planes):
            ax=axes[row,col]
            m=ax.imshow(plane.T,origin='lower',extent=(-210,210,-210,210),interpolation='bilinear',
                        cmap='RdBu_r' if col==3 else 'magma',vmin=-bound if col==3 else 0,vmax=bound if col==3 else 1)
            if row==0:
                ax.set_title(title,pad=12,size=13)
                ax.add_patch(Ellipse((0,0),320,220,ec='#73c4d3',fill=False,ls='--'))
            else:
                v=160 if row==1 else 110
                for side in [-v,v]:ax.axvline(side,color='#73c4d3',ls='--')
                for h in a['z'][::2]:ax.plot([-204,-189],[h,h],color='#73c4d3',lw=1.5)
            ax.set_xticks([-150,0,150]);ax.set_yticks([-150,0,150])
            ax.tick_params(labelbottom=row==2,labelleft=col==0,length=0,labelsize=9)
            if col==0:ax.set_ylabel(['Axial  ·  z = 0','Coronal  ·  y = 0','Sagittal  ·  x = 0'][row],size=11,weight='bold')
    fig.text(.06,.045,'Reference uses its own scale. Both RF maps share a scale. Red indicates higher attenuation and blue indicates lower.\nDashed lines mark the nominal outline. Cyan ticks mark the antenna heights.',size=10,linespacing=1.5)
    fig.savefig(OUT/'density.png',dpi=150)
    plt.close(fig)


def insert():
    fields=np.load(OUT/'insert.npz')['images']
    fig,axes=plt.subplots(1,2,figsize=(9.4,5.9))
    fig.subplots_adjust(top=.77,bottom=.19,left=.08,right=.96)
    fig.text(.07,.905,'Localization of the 30 mm lung insert',size=19,weight='bold')
    for ax,x,ns in zip(axes,fields,['4.28','13.06']):
        i,j,k=np.unravel_index(x.argmax(),x.shape)
        assert k==20
        u,v=i*10-200,j*10-200
        ax.imshow(x[:,:,20].T/x.max(),origin='lower',extent=(-205,205,-205,205),cmap='magma',interpolation='bilinear')
        ax.add_patch(Circle((79,12),15,fill=False,color='cyan',lw=2))
        ax.add_patch(Ellipse((0,0),320,220,fill=False,ec='white',ls='--',alpha=.6))
        ax.plot(u,v,'+',color='white',ms=14,mew=2)
        ax.set_title(f'{ns} ns   ·   peak error {np.hypot(u-79,v-12):.1f} mm',pad=9)
        ax.set_xticks([-150,0,150]);ax.set_yticks([-150,0,150])
    fig.text(.07,.052,'Axial slice at z = 0 mm. Cyan marks the true insert. The white cross marks the 3D peak.\nEach field is normalized to its own maximum to compare positions.',size=10)
    fig.savefig(OUT/'insert.png',dpi=150)
    plt.close(fig)


if __name__=='__main__':
    viewer()
    slices()
    insert()
