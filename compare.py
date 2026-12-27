"""Summarize completed shortlist solves and recalibrate square cavity scaling."""
from screen import *
from optimize import score
names=['square2','disk20','final12','final15','sq12','d33_r5.4','d33_r6.3']
with (OUT/'validation.csv').open('w',newline='') as h:
 w=csv.writer(h);w.writerow(['case','minimum_MHz','minimum_dB','2400_dB','2440_dB','2480_dB','worst_dB','mean_power_dB'])
 for n in names:w.writerow([n,*score(ROOT/'study'/n)])
fig,ax=plt.subplots(figsize=(9,5))
for n in names[:4]:
 with np.load(ROOT/'study'/n/'column.npz') as v:ax.plot(v['f_Hz']/1e6,db(v['S_rx'][:,0]),label=n)
ax.set(xlim=(2300,2550),ylim=(-25,0),xlabel='Frequency (MHz)',ylabel='S11 (dB)',title='Independent full-wave shortlist tests')
ax.axvspan(2400,2480,color='gray',alpha=.1);ax.legend();ax.grid(alpha=.2)
fig.tight_layout();fig.savefig(OUT/'validation.png',dpi=150)
theta,error=fit(ROOT/'study'/'sq12')
s,r=np.meshgrid(np.arange(280,300)/10,np.arange(55,91)/10)
f,q,R,L,rs=theta
response=reflection(F,f*square(s[...,None])/square(29.8),q,R*(np.sin(np.pi*r[...,None]/s[...,None])/np.sin(np.pi*7.7/29.8))**2,L,rs)
worst=db(response).max(axis=-1);i=np.unravel_index(worst.argmin(),s.shape)
result=dict(side_mm=float(s[i]),feed_mm=float(r[i]),worst_dB=float(worst[i]),fit=list(theta),fit_error=error)
(OUT/'square-refit.json').write_text(json.dumps(result,indent=2));print(result)
