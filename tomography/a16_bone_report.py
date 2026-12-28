"""Score blind dip detections after reconstruction, compare common-grid results."""
import csv
import numpy as np
from scipy.ndimage import gaussian_filter, label, maximum_filter, map_coordinates,convolve
from scipy.optimize import linear_sum_assignment
import matplotlib.pyplot as plt
from .a16_bones import dest,world,shape,xyz,roi,out
from .a16_arm import phantom,rho,nodes,freqs

ref=phantom(world.reshape(-1,3)).reshape(shape)
truth=np.load(out/'volumes.npz')['labels']
zrange=range(6,25)
def diptest(v,seed,threshold=.10):
    # Search all local depressions against a 10–15 mm annulus. Allow no peaks
    # or more than two. No reference labels are used to select detections.
    q=np.hypot(*np.mgrid[-3:4,-3:4])
    kernel=((q>=2)&(q<=3)).astype(float)
    smooth=gaussian_filter(v,(.75,.75,1.35))
    bg=convolve(smooth,kernel[:,:,None]/kernel.sum())
    score=bg-smooth
    good=(score==maximum_filter(score,(3,3,1)))&(score>threshold)&(bg>.55)&(seed>.35)
    return [world[:,:,z,:2][good[:,:,z]] for z in zrange]

def metrics(key,v,init,control=False,prev=None,threshold=.10):
    if prev is None:
        x=map_coordinates(v,((xyz-world[0,0,0])/[5,5,10]).transpose(3,0,1,2),order=1,mode='constant')
    else:x=prev
    lab=truth.copy()
    if control:lab[lab==4]=3
    r=lambda m:np.corrcoef(x[m],rho[lab[m]])[0,1]
    dip=1-x[truth==4].mean()/x[truth==3].mean()
    hit=pair=exact=single=0
    for z,pts in zip(zrange,diptest(v,init,threshold)):
        regions,n=label(ref[:,:,z]==4)
        assert n==2
        centers=np.array([world[:,:,z,:2][regions==i].mean(0) for i in [1,2]])
        dist=np.linalg.norm(centers[:,None]-pts[None],axis=2)
        ai,bi=linear_sum_assignment(dist)
        correct=(dist[ai,bi]<=10).sum()
        single+=correct
        pair+=len(pts)>=2
        hit+=correct==2
        exact+=correct==2 and len(pts)==2
    return [key,r(roi),r(lab>0),dip,single,pair,hit,exact]

def collect():
    records=[]
    for case in ['arm','control','extra1','extra2','extra4','extra8']:
        data=np.load(dest/(case+'.npz'))
        seed=data['initial']
        if case=='arm':
            for n,k in [('shadow','shadow_B_quad_all'),('calibrated','cal1_B_quad_all')]:
                prev=np.load(out/(n+'.npz'))[k]
                v=map_coordinates(prev,((world-xyz[0,0,0])/10).transpose(3,0,1,2),order=1)
                records.append(metrics(n,v,seed,prev=prev))
        for k in ['initial','phase_L','phase_H','phase_B','direct','joint_L','joint_H','joint_B']:
            if k in data:
                records.append(metrics(case+'_'+k,data[k],seed,case=='control'))
    with open(dest/'comparison.csv','w') as f:
        w=csv.writer(f)
        w.writerow(['test','volume_r','inside_r','dip_at_reference','matched_sites_of_38','any_pair_of_19',
                    'both_matched_of_19','both_no_extra_of_19'])
        w.writerows(records)
    with open(dest/"sensitivity.csv","w") as stream:
        writer=csv.writer(stream)
        writer.writerow(["test","threshold","matched_sites","any_pair","both_matched","both_no_extra"])
        for case in ["arm","control"]:
            a=np.load(dest/(case+".npz"))
            for key in ["phase_B","joint_B","joint_L","joint_H"]:
                for threshold in [.04,.06,.08,.10,.12,.15]:
                    writer.writerow([case+"_"+key,threshold,*metrics(key,a[key],a["initial"],case=="control",threshold=threshold)[4:]])
    return records

bg='#091727'
txt='#edf5ff'
muted='#a3bdd2'
plt.rcParams.update({'figure.facecolor':bg,'axes.facecolor':bg,'text.color':txt,'axes.labelcolor':muted,
                     'xtick.color':muted,'ytick.color':muted,'axes.edgecolor':bg,'font.size':10})
def images():
    a=np.load(dest/'arm.npz')
    b=np.load(dest/'control.npz')
    prev=np.load(out/'shadow.npz')['shadow_B_quad_all']
    prior=map_coordinates(prev,((world-xyz[0,0,0])/10).transpose(3,0,1,2),order=1)
    fig,axes=plt.subplots(3,6,figsize=(14,8))
    fig.subplots_adjust(left=.063,right=.985,top=.81,bottom=.095,wspace=.065,hspace=.095)
    fig.text(.055,.923,'16 × 8    /    Can we distinguish the two bones?',fontsize=22,weight='bold')
    fig.text(.055,.865,'Dual band   •   All polarization pairs   •   Cross sections through a simulated forearm',color=muted,fontsize=13)
    for i,(title,v) in enumerate(zip(['Reference','Prior transmission','Outer estimate','Amplitude + phase','Nonlinear fit','Bone-free fit'],
        [rho[ref],prior/prior.max(),a['initial'],a['phase_B'],a['joint_B'],b['joint_B']])):
        axes[0,i].set_title(title,size=12)
        for j,k in enumerate([21,15,9]):
            ax=axes[j,i]
            ax.imshow(v[:,:,k].T,origin='lower',extent=(-67.5,67.5,-67.5,67.5),vmin=0,vmax=1.15,cmap='magma',interpolation='nearest')
            ax.set_xlim(-55,55)
            ax.set_ylim(-50,50)
            if i>=3:
                pts=diptest(v,b['initial'] if i==5 else a['initial'])[k-6]
                if len(pts):ax.scatter(*pts.T,s=75,edgecolor='#5eefff',facecolors='none',lw=1.5)
            if i==0:ax.set_ylabel(f'z = {(k-15)*10} mm',fontsize=12)
            ax.set_xticks([])
            ax.set_yticks([])
    fig.text(.055,.038,'Cyan circles mark detected dips. Each panel spans 110 × 100 mm. The prior is peak-normalized. Other columns show density or fitted contrast.',color=muted,fontsize=11)
    fig.savefig(dest/'sections.png',dpi=150)
    plt.close(fig)

def waveforms():
    md=dest/'multi'
    arr=np.load(md/'tx4.npz')
    tx=48
    ts=np.arange(0,200,.25)
    az=np.arctan2(nodes[:,1],nodes[:,0])
    c=np.angle(np.exp(1j*az[arr['tx'][tx]]).mean())
    rx=[64+np.argmin(abs(np.angle(np.exp(1j*(az[64:80]-c-d))))) for d in [0,np.pi]]
    h,s,y,d,p=[arr[k][:,tx,rx] for k in ['transmitted','scatter','received','empty','incoherent_power']]
    fig,axs=plt.subplots(2,3,figsize=(14,7))
    fig.subplots_adjust(left=.07,right=.98,top=.79,bottom=.16,hspace=.48,wspace=.26)
    fig.text(.055,.915,'Four in-phase transmitters    /    Received field',fontsize=22,weight='bold')
    fig.text(.055,.86,f'H → H     •     TX 48–51     •     Adjacent-row receivers {rx[0]} and {rx[1]}     •     Fixed total transmit power',color=muted,fontsize=13)
    with open(md/'waveforms.csv','w') as stream:
        writer=csv.writer(stream)
        writer.writerow(['band','RX','time_ns','through_I','through_Q','scattered_I','scattered_Q','measured_I','measured_Q'])
        for row,(name,ids) in enumerate([('2.4 GHz',slice(5)),('5.8 GHz',slice(5,None))]):
            f=freqs[ids]
            basis=np.exp(-2j*np.pi*(f-f.mean())[:,None]*ts)/np.sqrt(len(f))
            for j in [0,1]:
                ax=axs[row,j]
                waves=np.stack([a[ids,j]@basis for a in [h,s,y]])
                writer.writerows([[name,rx[j],t,*np.stack([v.real,v.imag],1).ravel()] for t,v in zip(ts,waves.T)])
                ref=np.linalg.norm(d[ids,j])/np.sqrt(len(f))
                for w,col,lbl in zip(waves,['#52dccc','#ffa75f','#c4b2ff'],['Through','Scatter','Received']):
                    ax.plot(ts,20*np.log10(abs(w)/ref+1e-10),color=col,label=lbl,lw=1.3,alpha=.94)
                ax.set_title(name+('   /   Near side' if j==0 else '   /   Opposite side'))
                ax.set_xlabel('Synthetic envelope time (ns)')
                ax.set_ylabel('dB re empty RMS')
                ax.grid(alpha=.12)
            ax=axs[row,2]
            for j,col in enumerate(['#66cff6','#f9d65b']):
                q=10*np.log10(abs(h[ids,j]+s[ids,j])**2/p[ids,j])
                ax.plot(f*1000,q,'o-',color=col,label=['Near side','Opposite'][j])
            ax.axhline(0,color=muted,lw=1,ls=':')
            ax.set_title('Interference vs. incoherent power')
            ax.set_ylabel('dB')
            ax.set_xlabel('Frequency (MHz)')
            ax.grid(alpha=.12)
    axs[0,0].legend(fontsize=8,frameon=False,ncol=3,loc='lower center')
    axs[0,2].legend(fontsize=8,frameon=False)
    fig.text(.055,.035,'Coherent sums of sampled tones. The two bands have independent time references. These periodic envelopes do not separate individual echoes.',color=muted,fontsize=11)
    fig.savefig(md/'waveforms.png',dpi=150)
    plt.close(fig)
if __name__=='__main__':
    collect()
    images()
    waveforms()
