"""Equation-first TM11 disk sweep calibrated to saved openEMS port responses.
MHz, mm, ohm and nH. Estimates are conditional on the fitted stack and feed.
"""
import csv
import json
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares,brentq
from scipy.special import j1
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

C=299792.458
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'results'/'design'
H=1.2906
ER=4.3
X=1.841183781
F=np.arange(2400.,2481.)
def radius(d,er=ER,h=H):
    a=d*.5
    return a*np.sqrt(1+2*h/(np.pi*a*er)*(np.log(np.pi*a/(2*h))+1.7726))

def circular(d,er=ER,h=H):
    return X*C/(2*np.pi*radius(d,er,h)*np.sqrt(er))

def square(side,er=ER,h=H):
    eff=(er+1)/2+(er-1)/2/np.sqrt(1+12*h/side)
    dl=.412*h*(eff+.3)*(side/h+.264)/((eff-.258)*(side/h+.8))
    return C/(2*(side+2*dl)*np.sqrt(eff))

def overlap(d,r):
    return j1(X*r/radius(d))**2

def reflection(f,fr,q,R,L,rs):
    z=rs+2j*np.pi*f*1e-3*L+R/(1+1j*q*(f/fr-fr/f))
    return (z-50)/(z+50)

def fit(folder):
    with np.load(folder/'column.npz') as data:
        f=data['f_Hz']/1e6
        s=data['S_rx'][:,int(data['tx'])-1]
    peak=f[abs(s).argmin()]
    i=abs(f-peak)<130
    def error(theta):
        return (reflection(f[i],*theta)-s[i]).view(float)
    sol=least_squares(error,[peak,30,50,.8,1],bounds=([2150,3,5,0,0],[2700,100,200,5,10]))
    if not sol.success:raise RuntimeError(sol.message)
    return sol.x,float(np.sqrt(2*np.mean(sol.fun**2)))

def estimate(f,d,r,model,er=ER,h=H):
    fr,q,R,L,rs,refd,refr=model
    return reflection(f,fr*circular(d,er,h)/circular(refd),q,
                      R*overlap(d,r)/overlap(refd,refr),L,rs)

def db(s):return 20*np.log10(np.maximum(abs(s),1e-12))

def grid(models):
    # Evaluate every 1 MHz tone. Minimize worst reflection across calibration cases.
    D,R=np.meshgrid(np.arange(310,351)/10,np.arange(35,86)/10)
    s=np.stack([estimate(F,D[...,None],R[...,None],m) for m in models])
    return D,R,db(abs(s).max(axis=(0,3))),10*np.log10((abs(s)**2).mean(axis=(0,3)))

def run(paths):
    OUT.mkdir(exist_ok=True,parents=True)
    records=[]; models=[]
    for p in paths:
        cfg=json.loads((p/'setup.json').read_text())
        theta,err=fit(p)
        records.append([p.name,*theta,err])
        models.append((*theta,cfg['diameter'],cfg['feed']))
    with (OUT/'fit.csv').open('w',newline='') as h:
        w=csv.writer(h); w.writerow(['case','mode_MHz','Q','R_ohm','L_nH','series_ohm','complex_rms']);w.writerows(records)
    D,R,worst,mean=grid(models)
    rows=sorted(zip(worst.flat,mean.flat,D.flat,R.flat))
    with (OUT/'candidates.csv').open('w',newline='') as h:
        w=csv.writer(h);w.writerow(['worst_S11_dB','mean_power_dB','disk_mm','offset_mm'])
        w.writerows(rows)
    best=rows[0]; d,r=best[2:]
    print('Best, dB / mean / mm / mm',best)
    print('Raw cavity predictions for 2440 MHz',brentq(lambda x:circular(x)-2440,20,45),brentq(lambda x:square(x)-2440,20,45))
    print('Nominal P0 worst dB',max(db(estimate(F,32,5.4,m)).max() for m in models))
    print('Fit',records)
    with (OUT/'tolerance.csv').open('w',newline='') as h:
        w=csv.writer(h);w.writerow(['reference','epsilon_r','disk_mm','offset_mm','minimum_MHz','worst_S11_dB'])
        for p,m in zip(paths,models):
            for er in [4.1,4.2,4.3,4.4,4.5]:
                f=np.arange(2200.,2701.)
                s=db(estimate(f,d,r,m,er))
                w.writerow([p.name,er,d,r,f[s.argmin()],s[200:281].max()])
    fig,(a,b)=plt.subplots(1,2,figsize=(12,5))
    fig.subplots_adjust(left=.07,right=.97,bottom=.2,top=.75,wspace=.31)
    ink='#17354b';teal='#00786e'
    fig.text(.07,.91,'Which antenna dimensions merit a field solve?',color=ink,size=19,weight='bold')
    fig.text(.07,.836,'TM₁₁ circuit estimate   /   2,091 geometries   /   81 tones   /   '+', '.join(p.name for p in paths),color=ink,size=11)
    art=a.pcolormesh(D,R,worst,cmap='viridis_r',shading='nearest')
    fig.colorbar(art,ax=a,label='Worst reflection (dB)')
    a.plot(d,r,'*',color='#ffe089',ms=12,markeredgecolor=ink)
    a.plot(32,5.4,'wo',mec=ink)
    a.set(xlabel='Disk diameter (mm)',ylabel='Radial feed offset (mm)')
    for diam,feed,color,name in [(32,5.4,'#bc532c','P0'),(d,r,teal,'Screen pick')]:
        v=np.array([db(estimate(F,diam,feed,m)) for m in models])
        b.plot(F,v.mean(axis=0),color=color,lw=2,label=f'{name}   {diam:g} / {feed:g} mm')
        b.fill_between(F,v.min(axis=0),v.max(axis=0),color=color,alpha=.16)
    b.axhline(-10,ls=':',lw=1,c=ink);b.set(xlabel='Frequency (MHz)',ylabel='S11 (dB)',xlim=(2400,2480))
    b.legend(fontsize=9,loc='lower right');b.grid(alpha=.22)
    fig.text(.07,.045,'The star marks the modeled optimum. Shading spans calibration cases only. These estimates omit launch, switch and array loading.',color=ink,size=10)
    fig.savefig(OUT/'screen.png',dpi=150)
    return best

if __name__=='__main__':
    import sys
    paths=[ROOT/'study'/s for s in (sys.argv[1:] or ['mesh8','mesh10'])]
    run(paths)
