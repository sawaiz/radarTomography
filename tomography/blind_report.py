from blind_score import *
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import json,base64
bg='#081928'
labels=['Flat','Two angled panels','Curved','Doorway']
def plots():
    def setup(n,m,title,foot):
        fig,axes=plt.subplots(n,m,figsize=(2.1*m+1,2.65*n+1.3),facecolor=bg)
        fig.subplots_adjust(top=1-.95/fig.get_figheight(),bottom=.52/fig.get_figheight(),left=.091,right=.99,hspace=.13,wspace=.06)
        fig.text(.04,1-.37/fig.get_figheight(),title,color='white',size=15,weight='bold')
        fig.text(.04,.17/fig.get_figheight(),foot,color='#c9dfed',size=9)
        for a in axes.flat:
            a.set(xticks=[],yticks=[])
            for spine in a.spines.values():spine.set_visible(False)
        return fig,axes
    def show(ax,p,x,y,level=16):
        ax.imshow(10*np.log10(np.maximum(p/p.max(),1e-5)),cmap='inferno',origin='lower',vmin=-level,vmax=0,extent=[x[0],x[-1],y[0],y[-1]],aspect='equal',interpolation='bilinear')
    fig,axes=setup(2,5,'Cylinder   /   What do the opposite receivers add?', 'First trial   •   Brightness shows relative response within each view   •   3 cm voxels   •   100 radios on the A19 envelope')
    data=np.load(cache/'cyl_0.npz')['power']
    target=inside(points,offsets[0]).reshape(shape)
    for j,(p,title) in enumerate(zip([target,*data[:4]],['True volume','Local pairs','Reflections','Transmission loss','Equal blend'])):
        for i,ax in enumerate(axes[:,j]):
            a=p.max(0) if i==0 else p.max(2).T
            show(ax,a,cx if i==0 else cz,cy,12)
            if i==0:ax.set_title(title,color='white',size=11)
            if j==0:ax.set_ylabel(['Front','Side'][i],color='white',rotation=0,ha='right',labelpad=7)
    fig.savefig(out/'cylinder.png',dpi=145);plt.close(fig)
    fig,axes=setup(4,5,'Blind 3D focusing   /   Front projections','First trial   •   18 dB per view   •   Labels give estimated range   •   Left column uses the previous known depth')
    for i,z in enumerate([1,2,5,10]):
        prev=np.load(Path('build/wifi_human')/f'wideRandom_{z}.npz')['high']
        show(axes[i,0],prev,xs,ys,18)
        axes[i,0].set_ylabel(str(z)+' m',color='white',rotation=0,ha='right',labelpad=7)
        for j,name in enumerate(names):
            v=np.load(cache/f'{name}_{z}_0.npz')
            p=v['power'][:,:,:,2]
            est=v['seed']+dz[np.partition(p.reshape(len(dz),-1),-30,axis=1)[:,-30:].mean(1).argmax()]
            ax=axes[i,j+1]
            show(ax,v['power'][:,:,:,1].max(0),xs,ys,18)
            ax.text(.04,.04,f'{est:.2f} m',transform=ax.transAxes,fontsize=9,color='white',bbox=dict(fc=bg,alpha=.85,pad=1.8,ec='none'))
        if i==0:
            for a,title in zip(axes[i],['Prior flat',*labels]):a.set_title(title,color='white',size=11)
    fig.savefig(out/'blind.png',dpi=135);plt.close(fig)
def viewer():
    data={}
    def save(key,vol,z):
        level=np.clip(255+10*np.log10((vol/vol.max()).clip(1e-6))*255/30,0,255).astype('uint8')
        data[key]=[float(z),list(level.shape),base64.b64encode(level.tobytes()).decode()]
    for name in names:
        for depth in ranges:
            scene=np.load(cache/f'{name}_{depth}_0.npz')
            for i in range(1,3):save(f'{name}_{depth}_{i}',scene['power'][:,:,:,i],scene['seed'])
    for t,off in enumerate(offsets):
        for j,p in enumerate(np.load(cache/f'cyl_{t}.npz')['power'][:4]):save(f'cyl_{t}_{j}',p,0)
        save(f'cyl_{t}_4',inside(points,off).reshape(shape),0)
    template=Path('tomography/blind_view.html').read_text()
    (out/'viewer.html').write_text(template.replace('VOLUMES',json.dumps(data)))
if __name__=='__main__':
    plots()
    if Path('tomography/blind_view.html').exists():viewer()
