"""Run with python Ring32.py. Requires NumPy and Matplotlib. All lengths in mm."""
import numpy as np, matplotlib.pyplot as plt
import csv
N=32
R=30/np.tan(np.pi/N)
a=np.arange(N)*2*np.pi/N
with open('Ring32.csv','w') as f:
 w=csv.writer(f);w.writerow(['Tile','sector','X mm','Y mm','inward angle CCW deg'])
 for i,t in enumerate(a):w.writerow([i+1,1+i//8,round(R*np.sin(t),4),round(R*np.cos(t),4),(270-np.degrees(t))%360])
def signal(x,y,z,offset=0,f=2.442,single=False):
 # phase-only spherical-wave matched filter, point at origin
 t=a+offset
 r=np.sqrt((x[...,None]-R*np.sin(t))**2+(y[...,None]-R*np.cos(t))**2+z*z)
 p=np.exp(2j*np.pi*f*(r-np.hypot(R,z))/299.792458)
 s=p.sum(axis=-1)
 if single:return p[...,0]*(s-p[...,0])/(N-1)
 return (s*s-(p*p).sum(axis=-1))/(N*(N-1))
def db(s):return 20*np.log10(np.maximum(abs(s),1e-6))
def width(x,s):
 p=db(s);m=x>=0
 j=np.flatnonzero(p[m]<-3.0103)[0]
 return 2*np.interp(-3.0103,p[m][j-1:j+1][::-1],x[m][j-1:j+1][::-1])
fig,axs=plt.subplots(1,3,figsize=(13,4.9));fig.subplots_adjust(left=.055,right=.97,bottom=.22,top=.72,wspace=.31)
fig.text(.05,.91,'How sharply can a 32-tile ring focus?',weight='bold',size=19,color='#142e42')
fig.text(.05,.84,'2.442 GHz   /   609.2 mm opening   /   one point scatterer at the center   /   perfect phase calibration',size=11,color='#42586a')
grid=np.linspace(-140,140,301);X,Y=np.meshgrid(grid,grid)
x=np.linspace(-140,140,2801);y=x*0
for j in range(2):
 ax=axs[j];p=signal(X,Y,0,single=j==0);s=signal(x,y,0,single=j==0)
 print(j,width(x,s),width(x,signal(y,x,0,single=j==0)))
 im=ax.imshow(db(p),extent=(-140,140,-140,140),origin='lower',vmin=-32,vmax=0,cmap='magma')
 ax.contour(X,Y,db(p),[-3.0103],colors='white',linewidths=1)
 ax.set_title(['One transmitter, 31 receivers','All 992 directed paths'][j],weight='bold',size=11)
 ax.set_xlabel('Horizontal cut   %.1f mm FWHM'%width(x,s))
 ax.set_xticks([-100,0,100]);ax.set_yticks([-100,0,100])
axs[0].set_ylabel('Position (mm)')
ax=axs[2]
for j,(name,s) in enumerate([('1 TX',signal(x,y,0,single=True)),('32 TX',signal(x,y,0)),('32 TX + half-step',.5*(signal(x,y,0)+signal(x,y,0,np.pi/N)))]):
 print(name,width(x,s))
 ax.plot(x,db(s),color=['#ce644b','#007978','#16334b'][j],ls=['-','-','--'][j],lw=2,label=name)
ax.axhline(-3.0103,color='gray',ls=':',lw=1);ax.set(xlim=(-120,120),ylim=(-32,1),xlabel='Position (mm)',ylabel='Normalized power (dB)');ax.set_title('Horizontal cut through center',weight='bold',size=11);ax.legend(fontsize=9,loc='lower center');ax.grid(alpha=.15)
fig.text(.05,.052,'White contours mark half power. Phase-only free-space model, equal path weights. Body attenuation, coupling, reflections and noise are excluded.',size=9)
fig.savefig('Ring32.png',dpi=155)
for h in [100,150,200,300]:
 heights=np.arange(-h,h+1,20)
 v=np.mean([np.exp(4j*np.pi*2.442/299.792458*(np.hypot(R,x-z)-np.hypot(R,z))) for z in heights],axis=0)
 print('vertical span',2*h,'FWHM',width(x,v))
