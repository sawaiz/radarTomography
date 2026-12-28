"""Visual and quantitative comparisons for the large ring."""
import json
import numpy as np
from scipy.ndimage import label
from scipy.spatial.distance import cdist
from scipy.optimize import linear_sum_assignment
from .a16_bone_report import plt,diptest,muted,txt,bg
from .focus_array import tissue,world,folder,layouts,positions
from .a16_arm import rho
from .focus_limits import write

def truth(tag):
    a=tissue(world.reshape(-1,3),'rot' in tag).reshape(world.shape[:3])[:,:,15]
    if 'null' in tag:a[a==4]=3
    return a
def allmaps(tag):
    a=np.load(folder/('wave_'+tag+'.npz'))
    b=np.load(folder/('chirp_'+tag+'.npz'))
    m={'Seq. repeat':a['repeat'],'In phase':a['flat'],'Phase focus':a['focus'],'Adaptive':a['adaptive'],
       'Stepped sweep':b['sweep'],'Phase chirps':b['phase'],'Adaptive chirps':b['adaptive']}
    return m,a['seed']

def dips(v,seed,threshold=.1):
    return diptest(np.repeat(v[:,:,15:16],31,axis=2),seed,threshold)[9]

def sections():
    fig,ax=plt.subplots(4,6,figsize=(14,9.7))
    fig.subplots_adjust(left=.095,right=.985,wspace=.065,hspace=.095,top=.835,bottom=.092)
    fig.text(.045,.933,'32 × 8    /    Do the dips follow the bones?',fontsize=22,weight='bold')
    fig.text(.045,.885,'Large ring    •    Center slice    •    2.44 GHz tone and 2.400–2.480 GHz sweeps    •    Scalar multiple scattering',color=muted,fontsize=13)
    for row,(tag,title) in enumerate(zip(['wide','wide_rot','wide_null','wide_fine'],['Original','Bones turned 90°','No bones','Finer grid¹'])):
        m,seed=allmaps(tag)
        for col,name in enumerate(['Reference','Seq. repeat','Phase focus','Stepped sweep','Phase chirps','Adaptive chirps']):
            a=ax[row,col]
            v=rho[truth(tag)] if not col else m[name][:,:,15]
            a.imshow(v.T,origin='lower',extent=(-67.5,67.5,-67.5,67.5),vmin=0,vmax=1.15,cmap='magma',interpolation='nearest')
            if col:
                pts=dips(m[name],seed)
                if len(pts):a.scatter(*pts.T,s=96,edgecolor='#5eefff',facecolors='none',lw=1.65)
            if row==0:a.set_title(name,size=12)
            if col==0:a.set_ylabel(title,size=11)
            a.set_xlim(-55,55);a.set_ylim(-50,50)
            a.set_xticks([]);a.set_yticks([])
    fig.text(.055,.041,'Cyan circles mark dips above the 0.10 threshold. Each crop is 110 × 100 mm.   ¹ Original bones, 3.2 mm forward grid instead of 4 mm.',color=muted,fontsize=11)
    fig.savefig(folder/'controls.png',dpi=150)
    plt.close(fig)

def pointplot():
    a=np.load(folder/'psf.npz')
    fig,ax=plt.subplots(1,2,figsize=(12,5.1))
    fig.subplots_adjust(left=.08,right=.974,bottom=.21,top=.705,wspace=.19)
    fig.text(.06,.89,'Can two ideal points 28 mm apart be separated?',size=20,weight='bold')
    fig.text(.06,.802,'Air only    /    All off-diagonal links    /    Equal, coherent point scatterers    /    Lateral cut',color=muted,size=12)
    for i,f in enumerate(['2.44','5.8']):
        r=ax[i]
        for k,c,name in [('16','#e8ac63','16 × 8'),('wide','#4be1d2','32 × 8 · larger ring')]:
            r.plot(a['x'],10*np.log10(a[k+f+'pair']+1e-12),color=c,label=name,lw=2.3)
        for loc in [-14,14]:r.axvline(loc,ls=':',color=muted)
        r.axhline(-3,color=muted,lw=.7,ls='--')
        r.set_title(f+' GHz',weight='bold')
        r.set_xlim(-65,65);r.set_ylim(-21,1)
        r.set_xlabel('Lateral position (mm)')
        r.grid(alpha=.12)
        r.legend(frameon=False,loc='lower center')
    ax[0].set_ylabel('Relative power (dB)')
    fig.text(.055,.046,'Vertical markers show the true locations. The horizontal line indicates a 3 dB dip. This test excludes tissue losses and refraction.',color=muted)
    fig.savefig(folder/'resolution.png',dpi=150)
    plt.close(fig)

def stats():
    rows=[];payload={}
    for tag in ['16','16_null','wide','wide_rot','wide_null','wide_fine','wide_null_fine']:
        m,seed=allmaps(tag)
        region,count=label(truth(tag.replace('_null',''))==4)
        centers=np.array([world[:,:,15,:2][region==i].mean(0) for i in [1,2]])
        payload[tag]={'reference':rho[truth(tag)].T.tolist(),'models':{}}
        for name,v in m.items():
            entry={'values':np.round(v[:,:,15].T,4).tolist(),'points':{}}
            for th in [4,6,8,10,12,15]:
                points=dips(v,seed,th/100)
                entry['points'][th]=points.tolist()
                dist=cdist(centers,points)
                ii,jj=linear_sum_assignment(dist)
                rows.append([tag,name,th/100,len(points),int((dist[ii,jj]<=10).sum()),str(points.tolist())])
            payload[tag]['models'][name]=entry
        a=np.load(folder/('wave_'+tag+'.npz'))
        p=a['truth_points']
        roi=p[:,2]==0
        # Complex fields on the center plane for two independently chirped banks.
        b=np.load(folder/('chirp_'+tag+'.npz'))
        payload[tag]['fields']={'coords':p[roi,:2].tolist()}
        for name in ['phase','adaptive']:
            e=np.stack([b[name+str(i)][roi] for i in range(1,6)])
            payload[tag]['fields'][name]=np.round(np.stack((e.real,e.imag),axis=-1)*1e6,5).tolist()
    write('detections','layout method threshold candidates matched coordinates_mm',rows)
    return payload

if __name__=='__main__':
    from pathlib import Path
    sections();pointplot()
    payload=stats()
    src=Path(__file__).with_name('focus_view.html')
    from .focus_torso_report import render
    (folder/"explore.html").write_text(src.read_text().replace("DATA_JSON",json.dumps(payload,separators=(",",":"))).replace("CHEST_JSON",json.dumps(render(),separators=(",",":"))))
