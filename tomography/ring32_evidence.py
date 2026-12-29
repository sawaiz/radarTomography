"""Check whether changes in the reconstructed maps are supported by the linked data."""
from ring32_report import *
from scipy.interpolate import griddata
def main():
    fig,axes=setup(3,4,(13,8.4),'Do internal features survive a control experiment?','Same shell, noise and reconstruction settings   •   Columns 3 and 4 use the same 0–65 relative permittivity scale   •   All four panels in each row show the same area.')
    for i,(row,key,title) in enumerate([(22,'lungs','Chest'),(18,'liver','Abdomen'),(9,'femurs','Thighs')]):
        a,b=[np.load(work/f'inv_{row}_2{tag}.npz') for tag in ('','_null')]
        xx,yy=np.meshgrid(a['x'],a['y'],indexing='ij')
        from ring32_controls import removed
        labels=body(xx,yy,levels[row])
        alt=removed(xx,yy,labels,key)
        e=table()[2.437]
        for j,(im,t) in enumerate(zip([e[labels].real,e[alt].real,a['last'],b['last']],['Input','Altered input','Recovered','Recovered • altered'])):
            ax=axes[i,j]
            view(ax,im.T,[xx.min(),xx.max(),yy.min(),yy.max()],t if i==0 else '',title if j==0 else '','magma',65)
            ax.set(xlim=(-210,210),ylim=(-140,140))
    fig.savefig(out/'controls.png',dpi=125);plt.close(fig)
    fig,axes=setup(3,4,(13,8.5),'Differential imaging  /  A 30 mm change inside the simulated lung','Same color scale within each column   •   Cyan circle marks the test region for scoring   •   Diagnostic uses known background fields and 0.1° reference stability')
    for j,f in enumerate([.433,.65,.915,2.437]):
        a=np.load(work/f'band_{f}.npz');p=a['p'];sel=(abs(p[:,0])<157)&(abs(p[:,1])<108)
        vmax=max(a[key][sel].max() for key in ['motion','projected','null'])
        for i,(key,name) in enumerate([('motion','1 mm shift'),('projected','Corrected'),('null','No change')]):
            ax=axes[i,j];dx=2.5
            img=np.zeros((89,129))
            u=np.rint(p[sel]/dx).astype(int)
            img[u[:,1]+44,u[:,0]+64]=a[key][sel]
            view(ax,img,[-161.25,161.25,-111.25,111.25],f'{f:g} GHz' if i==0 else '',name if j==0 else '','inferno',vmax)
            ax.add_patch(plt.Circle((79,12),15,fill=False,color='#59ffef',lw=1.3))
    fig.savefig(out/'differential.png',dpi=125);plt.close(fig)
    data=np.load(out/'ring_iq.npz')['iq']
    assert data.shape==(32,2,64,64) and np.isfinite(data).all()
    for n in [32,64]:
        v=np.load(out/f'volume_{n}.npz')
        for key in ['transmission','wave_shadow','reflection','joint','blend']:
            assert v[key].shape==(32,47,111) and np.isfinite(v[key]).all()
    assert len(np.unique(np.load(work/'phantom.npy',mmap_mode='r')))==37
    print('Verified wave data, both volume sizes and 37 material labels including air.')
if __name__=='__main__':main()
