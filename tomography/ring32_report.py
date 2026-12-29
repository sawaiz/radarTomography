from ring32_inverse import *
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.ndimage import zoom
import base64
bg='#09192a';fg='#e9f7ff';muted='#bcd5eb'
def setup(n,m,size,title,note):
    fig,axes=plt.subplots(n,m,figsize=size,facecolor=bg,squeeze=False)
    fig.subplots_adjust(top=1-1.03/size[1],bottom=.5/size[1],left=.09,right=.985,hspace=.14,wspace=.06)
    for ax in axes.flat:
        ax.set(xticks=[],yticks=[])
        for spine in ax.spines.values():spine.set_visible(False)
    fig.text(.038,1-.39/size[1],title,color=fg,weight='bold',size=16)
    fig.text(.038,.17/size[1],note,color=muted,size=9)
    return fig,axes
def view(a,p,extent,title='',side='',cmap='inferno',maxval=1):
    a.imshow(p,extent=extent,vmin=0,vmax=maxval,cmap=cmap,origin='lower',interpolation='nearest')
    if title:a.set_title(title,color=fg,size=11)
    if side:a.set_ylabel(side,color=fg,rotation=0,ha='right',labelpad=7,size=10)
def main():
    v=np.load(out/'volume_64.npz')
    truth=table()[2.437][v['labels']].real
    fig,axes=setup(2,5,(13,8.7),'32 rings  ×  64 sites    /    Full-body reconstruction','Front and side projections   •   Each signal type is normalized separately   •   Linear display   •   The left column is the simulated object.')
    for j,(key,title) in enumerate(zip(['target','transmission','reflection','wave_shadow','joint'],['True occupancy','Transmission • rays','Reflection • waves','Transmission • waves','Weighted fusion'])):
        a=(v['labels']!=5) if key=='target' else v[key]
        for i in range(2):
            size=550 if i==0 else 230
            view(axes[i,j],a.max(1+i),[-size,size,-865,865],title if i==0 else '',['Front','Side'][i] if j==0 else '')
    fig.savefig(out/'exterior.png',dpi=140);plt.close(fig)
    fig,axes=setup(4,4,(12.3,10.2),'Can the nonlinear solver recover internal anatomy?','Relative permittivity   •   Common 0–65 scale   •   The first column alone uses anatomical labels   •   Ring numbers start at 1.')
    for i,(row,label) in enumerate([(29,'Head'),(22,'Chest'),(18,'Abdomen'),(9,'Thighs')]):
        v0=np.load(work/f'inv_{row}_2.npz')
        xx,yy=np.meshgrid(v0['x'],v0['y'],indexing='ij')
        ideal=table()[2.437][body(xx,yy,levels[row])].real
        for j,(a,title) in enumerate(zip([ideal,v0['first'],np.load(work/f'inv_{row}_0.npz')['estimate'],v0['estimate']],['Known anatomy','Outer-shape prior','Opposite links + prior','All links + prior'])):
            x=v0['x'];y=v0['y']
            view(axes[i,j],a.T,[x.min(),x.max(),y.min(),y.max()],title if i==0 else '',f'{label}\nRing {row+1}' if j==0 else '','magma',65)
            axes[i,j].set(xlim=(-210,210),ylim=(-140,140))
    fig.savefig(out/'internal.png',dpi=140);plt.close(fig)
    data={}
    for n in (64,32):
        v=np.load(out/f'volume_{n}.npz')
        for key in ['transmission','reflection','wave_shadow','joint','blend','truth']:
            p=v[key] if key!='truth' else truth/65
            raw=(255*np.clip(p,0,1)).astype('uint8')
            data[f'{n}_{key}']=base64.b64encode(raw.tobytes()).decode()
    if Path('tomography/ring32_view.html').exists():
        (out/'viewer.html').write_text(Path('tomography/ring32_view.html').read_text().replace('RINGDATA',json.dumps(data)))
if __name__=='__main__':main()
