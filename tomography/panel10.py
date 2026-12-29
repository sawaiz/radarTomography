"""Ideal, single-tone, coherent, bistatic point response of staggered A19 tiles."""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.optimize import brentq

root=Path(__file__).resolve().parents[1]
out=root/'results/tomography/panel10'
out.mkdir(exist_ok=True, parents=True)
c=299792458.
d=.0644
j,i=np.indices((10,10)).reshape(2,-1)
xy=d*np.c_[i+.5*(j%2)-4.75,(j-4.5)*np.sqrt(3)/2]
def match(f,high=True):
    def ft(port):
        t,v=np.loadtxt(out/('high' if high else 'low')/('port_'+port+('3' if high else '1')),comments='%').T
        return v@np.exp(-2j*np.pi*t[:,None]*f)*np.mean(np.diff(t))
    u,h=ft('ut'),ft('it')
    return 20*np.log10(abs((u-50*h)/(u+50*h)))
def width(lam,z,axis):
    r0=np.sqrt(z*z+(xy**2).sum(axis=1))
    def norm(r):
        return np.sum(r**-2)**2-np.sum(r**-4)
    def power(x):
        r=np.sqrt(z*z+((xy-x*np.eye(2)[axis])**2).sum(axis=1))
        a=np.exp(2j*np.pi*(r-r0)/lam)/(r*r0)
        # Sum the ordered tx/rx products excluding self terms.
        return abs(a.sum()**2-a@a)**2/(norm(r)*norm(r0))
    assert abs(power(0)-1)<1e-10
    return 2*brentq(lambda x:power(x)-.5,0,lam*(z+.3))
if __name__=='__main__':
    fig,axs=plt.subplots(1,2,figsize=(12,4.6),layout='constrained')
    # Candidate US HT20 centers. Confirm local channel mask before hardware tests.
    channels=np.r_[1:12,36:49:4,149:166:4]
    freq=np.where(channels<15,2407,5000)+5*channels
    s=np.r_[match(freq[:11]*1e6,False),match(freq[11:]*1e6)]
    np.savetxt(out/'match.csv',np.c_[channels,freq,s],delimiter=',',header='channel,MHz,S11_dB',comments='',fmt=['%d','%d','%.3f'])
    print(np.c_[channels,freq,s])
    rows=[]
    for ch,mhz in zip(channels,freq):
        ghz=mhz/1000
        lam=c/(ghz*1e9)


        zs=[.5,1,2,3,5,10]
        w=np.array([[100*width(lam,z,a) for a in (0,1)] for z in zs])

        rows.extend([[ch,ghz,z,*v] for z,v in zip(zs,w)])
        if ch not in (6,36,161): continue
        color={6:"#007776",36:"#cb490a",161:"#5c45a5"}[ch]
        axs[0].plot(zs,w[:,0],'.-',label=f'{ghz:g} GHz',color=color)
        axs[0].fill_between(zs,*w.T,color=color,alpha=.18)
        theta=np.linspace(-90,90,1801)
        b=np.exp(2j*np.pi*xy[:,1,None]*np.sin(np.radians(theta))/lam)
        p=abs(b.sum(0)**2-(b*b).sum(0))/9900
        axs[1].plot(theta,20*np.log10(p.clip(1e-4)),color=color,label=f'{ghz:g} GHz')
    axs[0].set(xlabel='Distance (m)',ylabel='Half-power width (cm)',title='Broadside focus   /   shading spans horizontal to vertical')
    axs[1].set(xlabel='Elevation from panel normal (degrees)',ylabel='Relative response (dB)',ylim=(-50,2),xlim=(-90,90),title='Far-field vertical cut   /   broadside steering')
    for ax in axs:
        ax.legend();ax.grid(alpha=.2)
    fig.suptitle('10 × 10 staggered panel    •    64.4 mm pitch    •    9,900 coherent paths    •    ideal isotropic elements',weight='bold')
    fig.savefig(out/'panel.png',dpi=160)
    np.savetxt(out/'width.csv',rows,delimiter=',',header='channel,GHz,distance_m,horizontal_cm,vertical_cm',comments='',fmt='%.5f')
