"""Summarize physical target coupling separately from reconstruction and spatial resolution."""
from phase_ring import *
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
def run():
    with (out/'focus.csv').open('w') as stream:
        writer=csv.writer(stream)
        writer.writerow(['case','reciprocity_error','target_vs_peak_dB','peak_miss_mm','half_target_x_mm','half_target_y_mm','half_target_z_mm','relative_drive_dB'])
        for fn in sorted(out.glob('maxwell*.npz')):
            v=np.load(fn);p=v['p'];c=v['center']
            P=np.sum(abs(v['field'])**2,axis=0);m=(v['labels']!=5)&(abs(p[:,0])<200)
            i=np.argmin(np.linalg.norm(p-c,axis=1));j=(P*m).argmax()
            assert np.isfinite(P).all() and v['reciprocity']<.01 and np.isclose(np.linalg.norm(v['w']),1)
            widths=[]
            for a in range(3):
                sl=np.flatnonzero(np.all(np.delete(p-c,a,axis=1)==0,axis=1))
                widths.append(width(P[sl],list(sl).index(i),np.diff(p[sl,a])[0]))
            row=[fn.stem,float(v['reciprocity']),10*np.log10(P[i]/P[j]),np.linalg.norm(p[j]-c),*widths,20*np.log10(abs(v['rx'][-1])/np.linalg.norm(v['transfer'][v['tx']]))]
            print(row[0],np.round(row[2:],1));writer.writerow(row)
    data=np.genfromtxt(out/'scan.csv',dtype=None,encoding='utf8',delimiter=',',names=True)
    with (out/'algorithm.csv').open('w') as stream:
        w=csv.writer(stream);w.writerow(['GHz','method','median_miss_mm','in_15mm_of_32','median_peak_vs_blank_dB'])
        for f in [.256,.512,.65,.915]:
            for method in ['matched','projected','rank1']:
                a=data[(data['GHz']==f)&(data['method']==method)]
                assert len(a)==32
                row=[f,method,np.median(a['miss_mm']),sum(a['miss_mm']<=15),np.median(a['peak_vs_null_dB'])]
                print(f,method,np.round(row[2:],2));w.writerow(row)
    fig,axes=plt.subplots(2,3,figsize=(12,7.8),facecolor='#071524')
    fig.subplots_adjust(left=.095,right=.98,top=.835,bottom=.115,wspace=.25,hspace=.32)
    fig.text(.055,.923,'3D phase conjugation   /   Lung target, 512 positions',color='white',size=19,weight='bold')
    white='#cde0ef'
    with (out/'echo.csv').open('w') as h:
        w=csv.writer(h);w.writerow(['GHz','changed_vs_total_dB','normalized_echo_correlation','median_error_dB'])
        for i,f in enumerate([.256,.512]):
            tag=f'{f}_12.5_10_512'
            split=np.load(out/f'maxwell_{tag}_split.npz')
            delta=np.load(out/f'delta_{tag}.npy')[1:512:2]
            ref=split['rx'][1:512:2];g=split['transfer'][1::2]
            rng=np.random.default_rng(42)
            err=ref*((1+.001*rng.normal(size=(500,256)))*np.exp(1j*np.deg2rad(.1)*rng.normal(size=(500,256)))-1)
            row=[f,20*np.log10(np.linalg.norm(delta)/np.linalg.norm(ref)),abs(np.vdot(unit(delta),unit(g))),20*np.log10(np.linalg.norm(delta)/np.median(np.linalg.norm(err,axis=1)))]
            print('echo',row);w.writerow(row)
            for j,(method,title) in enumerate([('pc','Transmit field'),('return','Backpropagated change'),('noisy','Change + reference error')]):
                fn=out/f'maxwell_{tag}_{method}.npz'
                v=np.load(fn);p=v['p'];c=v['center']
                sel=(p[:,2]==c[2])&(abs(p[:,0])<=200)
                P=np.sum(abs(v['field'][:,sel])**2,axis=0)
                a=axes[i,j];a.set_facecolor('#071524')
                q=p[sel];a.scatter(q[:,0],q[:,1],c=10*np.log10(P/P.max()),cmap='inferno',vmin=-25,vmax=0,s=69,marker='s',linewidth=0)
                a.contour(q[:,0].reshape(-1,33),q[:,1].reshape(-1,33),(v['labels'][sel]!=5).reshape(-1,33),levels=[.5],colors='#ffffff',linewidths=.6)
                a.set_aspect('equal');a.set_xlim(-200,200);a.set_ylim(-156,156)
                a.add_patch(plt.Circle(c[:2],16,color='#50ffef',fill=False,lw=1.6))
                a.tick_params(colors=white,labelsize=8);a.set_xlabel('x (mm)',color=white)
                if i==0:a.set_title(title,color='white',fontsize=12)
                if j==0:a.set_ylabel(f'{int(1000*f)} MHz     •     y (mm)',color=white)
    fig.text(.055,.028,'Cyan circle marks the target. Each view spans 25 dB relative to its own peak. The return uses 256 transmitters and 256 receivers.',color=white,fontsize=10)
    fig.savefig(out/'focus.png',dpi=145)
if __name__=='__main__':run()
