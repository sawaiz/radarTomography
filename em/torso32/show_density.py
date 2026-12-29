"""Static slices and portable 3D viewer for measured-link inversions."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse
from ring_image import OUT
import sys
pol=sys.argv[1] if len(sys.argv)>1 else None
if pol:
    OUT=OUT/("fixed_"+pol)
mode="Fixed "+pol+" only" if pol else "H and V at both ends"

keys=['conductivity','in_plane','transmission','reflection','interference','cross_only']
labels=['Phantom reference','Same level','Transmission','Reflection','Interference','Cross-level only']
notes=['Conductivity • S/m','704 paths','5,376 paths','5,312 paths','5,376 synthetic pairs','4,672 paths']
d=np.load(OUT/'density.npz')
images=[d[k] for k in keys]
limit=max(images[i].max() for i in (1,2,4,5))
caps=[images[0].max(),limit,limit,images[3].max(),limit,limit]
values=[x/c for x,c in zip(images,caps)]
report=json.loads((OUT/'density.json').read_text())
plt.rcParams.update({'font.family':'DejaVu Sans','text.color':'#18354c','axes.titleweight':'bold'})


def slices():
    fig,axes=plt.subplots(3,5,figsize=(15,10.1))
    fig.subplots_adjust(left=.073,right=.976,top=.788,bottom=.095,wspace=.045,hspace=.065)
    fig.text(.04,.943,'What changes when the receivers span eight levels?',size=23,weight='bold')
    fig.text(.04,.90,'32 × 8 ring   /   64 transmitting sites   /   13 frequencies   /   '+mode+'   /   Coordinates in mm',size=12)
    for col,x in enumerate(values[:5]):
        for row,(plane,yname) in enumerate([(x[:,:,7],'Y'),(x[:,10,:],'Z'),(x[10,:,:],'Z')]):
            ax=axes[row,col]
            ax.imshow(plane.T,extent=[-210,210,-210,210],origin='lower',cmap='magma',vmin=0,vmax=1,interpolation='bilinear')
            ax.set_xticks([-150,0,150]);ax.set_yticks([-150,0,150])
            ax.tick_params(length=2,labelsize=8,labelleft=col==0,labelbottom=row==2)
            if row==0:
                ax.set_title(labels[col],fontsize=13,pad=22)
                ax.text(.5,1.032,notes[col],transform=ax.transAxes,ha='center',size=10)
                ax.add_patch(Ellipse((0,0),320,220,ec='#a7e8ed',lw=1,ls='--',fill=False))
            else:
                width=160 if row==1 else 110
                for side in [-width,width]:
                    ax.axvline(side,ls='--',color='#a7e8ed',lw=.85)
                if col==2:
                    for z in d['z'][::2]:
                        ax.plot([-204,-189],[z,z],lw=2,color='#75fbf4')
            if col==0:
                ax.set_ylabel(['Axial  •  z = 0','Coronal  •  y = 0','Sagittal  •  x = 0'][row],size=12,weight='bold',labelpad=10)
    fig.text(.041,.043,'Dashed lines show the known outline. Cyan ticks mark sensor levels. Attenuation maps share a scale. Reflection and conductivity each use their own peak.',size=10)
    fig.savefig(OUT/'density.png',dpi=155)
    plt.close(fig)


def levels():
    fig,(ax,bx)=plt.subplots(1,2,figsize=(12,5.3),gridspec_kw={'width_ratios':[1,1.25]})
    fig.subplots_adjust(top=.78,bottom=.17,left=.07,right=.95,wspace=.43)
    fig.text(.04,.916,'Cross-level paths improve prediction of unseen links',fontsize=19,weight='bold')
    loss=np.loadtxt(OUT/'layer_loss_db.csv',delimiter=',')
    ax.imshow(loss,origin='lower',cmap='viridis')
    for i,j in np.ndindex(loss.shape):
        ax.text(j,i,f'{loss[i,j]:.1f}',va='center',ha='center',fontsize=8,
                color='black' if loss[i,j]>np.percentile(loss,65) else 'white')
    ax.set_xticks(range(8),range(1,9));ax.set_yticks(range(8),range(1,9))
    ax.set(title='Median opposite-side loss (dB)',xlabel='Receiver level',ylabel='Transmitter level')
    rank=[1,4,5,2]
    err=[report['fits'][keys[i]]['holdout_rmse']*20/np.log(10) for i in rank]
    bx.barh(np.arange(4),err,color=['#8b9eb1','#8964aa','#4e88ba','#0c837f'],height=.58)
    for i,v in enumerate(err):
        bx.text(v+.03,i,f'{v:.2f}',va='center',size=12)
    bx.set_yticks(range(4),[labels[i] for i in rank])
    bx.set(xlim=(0,max(2.5,max(err)*1.22)),title='Held-out attenuation error (dB RMS)',xlabel='Lower is better')
    bx.spines[['top','right','left']].set_visible(False)
    fig.text(.04,.04,'1,068 held-out receiver links. The reflection image estimates scattering and has no equivalent attenuation prediction.',size=10)
    fig.savefig(OUT/'levels.png',dpi=150)
    plt.close(fig)


def viewer():
    palette=(plt.get_cmap('magma')(np.linspace(0,1,256))[:,:3]*255).astype(int)
    fields=[np.rint(x*255).astype('u1').ravel().tolist() for x in values]
    template=Path(__file__).with_name('density_view.html').read_text()
    template=template.replace('Inside the simulated ring', 'Inside the simulated ring • '+mode)
    doc=template.replace('__FIELDS__',json.dumps(fields,separators=(',',':'))).replace('__PALETTE__',json.dumps(palette.tolist())).replace('__LABELS__',json.dumps(labels))
    (OUT/'density.html').write_text(doc)

if __name__=='__main__':
    slices()
    levels()
    viewer()
