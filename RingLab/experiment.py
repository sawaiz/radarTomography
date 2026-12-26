"""Reproduce the ideal model. Run inside this directory, Python 3 + NumPy + Matplotlib."""
import numpy as np, matplotlib.pyplot as plt, csv
from pathlib import Path
out=Path(__file__).resolve().parent
c=299792458000. # mm/s
a=2*np.pi*np.arange(32)/32
R=30/np.tan(np.pi/32)
p=R*np.column_stack((np.sin(a),np.cos(a),np.zeros_like(a)))
assert np.max(abs(p[:,:2]-np.loadtxt(out/'Ring32.csv',skiprows=1,usecols=(2,3),delimiter=',')))<.0001
F=np.arange(2400,2481)*1e6
def path(q,z):
 return np.linalg.norm(q[:,None,:]-p[None,:,:]-np.array([0,0,z]),axis=2)
def scatter(q,weights,z):
 # Normalized scattered field only. One row per rx, one column per tx. exp(+jwt) convention.
 h=np.exp(-2j*np.pi/c*F[:,None,None]*path(np.array(q),z)[None,:,:])
 return np.einsum('fmr,fmt,m->frt',h,h,weights)
ds=scatter([[45,-35,12],[-45,35,-12]],[1,.65],0)
assert np.allclose(ds,ds.swapaxes(1,2))
np.savez_compressed(out/'ideal_delta.npz',f_Hz=F,ports_mm=p,delta=ds,targets_mm=[[45,-35,12],[-45,35,-12]],weights=[1,.65])
# Matched filter uses sum over pairs of (phase_tx * phase_rx).
# This factorization avoids allocating a voxel x frequency x 32 x 32 array.
def cut(u,axis,heights,tones,objects=(0.,),mask='all',origin=(0,0,0)):
 unit=np.eye(3)[axis]
 cand=np.array(origin)+u[:,None]*unit
 v=np.zeros(len(u),complex)
 for z in heights:
  rv=path(cand,z)
  for point in objects:
   r=rv-path(np.array(origin)[None,:]+unit*point,z)
   for freq in np.array_split(tones,max(1,len(tones)//9)):
    w=np.exp((2j*np.pi/c)*freq[:,None,None]*r)
    s=w.sum(2);diag=(w*w).sum(2)
    y={'all':s*s,'trans':s*s-diag,'refl':diag,'one':w[:,:,0]*(s-w[:,:,0])}[mask]
    v+=y.sum(0)
 return abs(v)/abs(v).max()
def width(u,y):
 m=np.argmin(abs(u))
 def cross(i):
  j=i[0];return np.interp(2**-.5,[y[j],y[j-1]],[u[j],u[j-1]])
 return 2*cross(np.where((u>0)&(y<2**-.5))[0])
def db(y):return 20*np.log10(y.clip(1e-6))
u=np.arange(-120,120.01,.5)
curves=[];rows=[]
for name,axis,z,f,mask in [
 ('1 TX, 31 RX',0,[0],[2.442e9],'one'),
 ('992 transmissions',0,[0],[2.442e9],'trans'),
 ('32 reflections',0,[0],F,'refl'),
 ('992 transmissions',0,[0],F,'trans'),
 ('Full matrix',0,[0],F,'all'),
 ('Full matrix',0,range(-300,301,20),F,'all'),
 ('Full matrix',2,range(-300,301,20),F,'all')]:
 y=cut(u,axis,z,f,mask=mask);curves.append(y)
 rows.append([name,'xz'[axis//2],len(z),len(f),round(width(u,y),2)])
print(rows)
with open(out/'point_widths.csv','w') as f:
 w=csv.writer(f);w.writerow(['Selection','Axis','Ring positions','Tones','Power FWHM mm']);w.writerows(rows)
fig,ax=plt.subplots(1,2,figsize=(11,4.6))
fig.subplots_adjust(left=.075,right=.975,bottom=.22,top=.75,wspace=.22)
fig.text(.075,.9,'What can a perfect 32-port ring separate?',size=17,weight='bold',color='#17354b')
for i,col,tag in [(4,'#087a76','One plane, horizontal'),(5,'#ce6538','31 planes, horizontal'),(6,'#264667','31 planes, vertical')]:
 ax[0].plot(u,db(curves[i]),color=col,label=tag)
ax[0].axhline(-3.01,color='gray',ls=':',lw=1)
ax[0].set(title='One point at the center',ylim=(-24,.8),xlim=(-85,85))
for sep,col in zip([35,45,55],['#087a76','#ce6538','#264667']):
 y=cut(u,0,[0],F,(-sep/2,sep/2))
 print(sep,round(db(y)[240],2),u[np.argmax(y)])
 ax[1].plot(u,db(y),color=col,label=f'{sep} mm apart')
ax[1].set(title='Two equal, in-phase points in one plane',ylim=(-16,.7),xlim=(-70,70))
for h in ax:
 h.grid(alpha=.2);h.set_xlabel('Position (mm)');h.legend(fontsize=8,loc='lower center',framealpha=.95)
ax[0].set_ylabel('Relative power (dB)')
fig.text(.075,.036,'Ideal phase-only backprojection   /   2.400–2.480 GHz   /   81 tones   /   each curve normalized separately',size=10)
fig.savefig(out/'resolution.png',dpi=165)
