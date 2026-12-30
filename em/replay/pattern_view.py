"""Model uncertainty and free-source check for the photo-based test fixture."""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import csv,json
out=Path('results/tomography/replay')
models=['free','y','x','y_lead','x_lead']
az=np.arange(0,360,10)
el=np.arange(-90,91,10)
theta=np.deg2rad(az)
e=np.deg2rad(el)[:,None]
expected=1-(np.sin(theta)*np.cos(e))**2
fig,axes=plt.subplots(1,3,figsize=(14,6.6),subplot_kw=dict(projection='polar'))
fig.subplots_adjust(left=.045,right=.96,top=.69,bottom=.15,wspace=.31)
fig.text(.04,.914,'Red C3 Super Mini    /    Estimated angular response',fontsize=20,color='#123044',weight='bold')
fig.text(.04,.835,'2.412 GHz    •    Relative power in dB    •    Two possible antenna current directions    •    Simulation only',fontsize=12,color='#123044')
stats={}
with (out/'supermini.csv').open('w',newline='') as stream:
    writer=csv.writer(stream,lineterminator='\n')
    writer.writerow(['source_model','GHz','probe_mm','az_deg','el_deg','relative_dB'])
    for j,key in enumerate(models):
        data=np.load(Path('build/replay')/(key+'.npz'))
        P=data['power']
        P/=P.max((-2,-1),keepdims=True)
        db=10*np.log10(P.clip(min=1e-10))
        stats[key]=dict(end_ns=float(data['end_ns']),radius_corr=float(np.corrcoef(P[0,0].ravel(),P[0,1].ravel())[0,1]))
        if key=='free':
            corr=np.corrcoef(P[0,1].ravel(),expected.ravel())[0,1]
            stats[key]['analytic_corr']=float(corr)
            assert corr>.97
        for fi,f in enumerate(data['f']):
            for r,mm in enumerate([140,200]):
                for i,angle in enumerate(el):
                    for k,bearing in enumerate(az):writer.writerow([key,f,mm,bearing,angle,round(db[fi,r,i,k],3)])
        if j==0:continue
        d=db[0,1]
        stats[key]['axes_db']=[round(float(v),1) for v in [d[9,0],d[9,9],d[9,18],d[9,27],d[18,0],d[0,0]]]
        for col,a in enumerate(axes):
            if col==0:
                u,y=theta,d[9]
            else:
                k=0 if col==1 else 9
                u=np.r_[e[:,0],np.pi-e[-2:0:-1,0]]
                y=np.r_[d[:,k],d[-2:0:-1,k+18]]
            a.plot(np.r_[u,u[0]],np.r_[y,y[0]].clip(-25,0),color=['#047786','#ae4d19'][(j-1)%2],
                   ls='-' if j<=2 else '--',lw=2,label=['Along chip','Along board','Along chip + lead','Along board + lead'][j-1])
for a,title in zip(axes,['XY  ·  board plane','XZ  ·  length cut','YZ  ·  width cut']):
    a.set_ylim(-25,0);a.set_yticks([-20,-10,0]);a.set_title(title,pad=14)
    a.set_xticks(np.arange(4)*np.pi/2,labels=['+X','+Y','−X','−Y'] if a==axes[0] else
                 (['+X','+Z','−X','−Z'] if a==axes[1] else ['+Y','+Z','−Y','−Z']))
    a.grid(alpha=.3)
fig.legend(*axes[0].get_legend_handles_labels(),loc='lower center',ncol=4,frameon=False)
fig.savefig(out/'pattern.png',dpi=150)
(out/'pattern.json').write_text(json.dumps(stats,indent=2)+'\n')
print(stats)
# Select a horizontal starting angle before any hardware measurements.
cuts=[]
for key in models[1:]:
    a=np.load(Path('build/replay')/(key+'.npz'))['power']
    cuts.append(10*np.log10(a[:,:,9,:]/a.max(axis=(-2,-1))[:,:,None]))
worst=np.min(cuts,axis=(0,1,2))
print('Lowest relative power across all simulated cases and tones by bearing',list(zip(az.tolist(),worst.round(1).tolist())))
