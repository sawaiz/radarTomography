"""Paired 60 GHz sampling diagnostic, separate cache from main comparisons."""
import panel_human as m
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.ndimage import gaussian_filter
def main():
    grid=m.array(10)
    xy=grid.copy()
    rng=np.random.default_rng(613)
    xy[:,:2]+=rng.uniform(-.019,.019,(100,2))
    xy[:,:2]=(xy[:,:2]-xy[:,:2].min(0))/np.ptp(xy[:,:2],axis=0)*np.ptp(grid[:,:2],axis=0)+grid[:,:2].min(0)
    xy[:,:2]-=xy[:,:2].mean(0)
    original=m.cache
    m.cache=original/'irregular'
    m.cache.mkdir(exist_ok=True)
    m.array=lambda n:xy
    fig,axs=plt.subplots(3,4,figsize=(9,8.6),facecolor='#0b1827')
    for j,z in enumerate([2,5,10]):
        rows=m.solve(60,z,10,5)
        for i,folder in enumerate([original,m.cache,m.cache]):
            im=np.load(folder/f'10_60_{z}.npz')['power'][m.cases.index('combined' if i<2 else 'better')]
            p=gaussian_filter(im,.02/m.step)
            a=axs[i,j+1]
            a.imshow(m.db(p/np.percentile(p,99.95)),origin='lower',cmap='inferno',vmin=-20,vmax=0)
            if i==0:a.set_title(f'{z} m',color='white')
    for a,pos,name in zip(axs[:,0],[grid,xy,xy],['Regular','Irregular','Irregular\n20 dB less leakage']):
        a.scatter(*pos[:,:2].T,s=7,color='#67ddcc')
        a.set_aspect('equal');a.set_title(name,color='white')
    for a in axs.flat:a.axis('off')
    fig.suptitle('60 GHz   /   100 elements, same aperture and power',color='white',fontsize=15)
    fig.subplots_adjust(top=.91,bottom=.07,hspace=.06,wspace=.02,left=.025,right=.985)
    fig.text(.04,.02,'One paired trial   •   10° phase error and leakage   •   20 dB display range per image',color='white')
    fig.savefig(m.out/'spacing60.png',dpi=120)
if __name__=='__main__':main()
