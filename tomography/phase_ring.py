"""Circular 2-D field control with heterogeneous line-source Helmholtz backgrounds."""
from ring32 import body,sites,levels,work,fields,out as prev
import ring32 as ring
import numpy as np,csv,json
from scipy.ndimage import gaussian_filter
from scipy.spatial.distance import cdist
from pathlib import Path
out=Path('results/tomography/phase_ring')
tmp=Path('build/phase_ring')
for d in (out,tmp):d.mkdir(exist_ok=True,parents=True)
def database():
    file=out/'dielectric.csv'
    if not file.exists():
        data=json.load(open('build/focusitis.json'))
        with file.open('w') as h:
            w=csv.writer(h);w.writerow(['GHz','row','tissue','epsilon_r','conductivity_S_m'])
            for f in [.256,.512,.65,.915]:
                omega=2*np.pi*f*1e9
                for r in ring.tissues:
                    v=np.array([float(data['A'+col+str(r)]) for col in 'BCDEFGHIJKLMNO'])
                    q=v[0]+1j*v[7]/(omega*8.8541878128e-12)
                    for j,scale in zip([1,4,8,11],[1e-12,1e-9,1e-6,1e-3]):
                        q+=v[j]/(1+(-1j*omega*v[j+1]*scale)**(1-v[j+2]))
                    w.writerow([f,r,data['B'+str(r)],q.real,q.imag*omega*8.8541878128e-12])
    e={}
    for row in csv.DictReader(file.open()):
        f=float(row['GHz']);r=int(row['row'])
        e.setdefault(f,np.ones(120,complex))[r]=float(row['epsilon_r'])+1j*float(row['conductivity_S_m'])/(2*np.pi*f*1e9*8.8541878128e-12)
    return e
def width(p,at,spacing):
    # Connected half-power interval containing the target. Does not imply a peak there.
    lo=hi=at
    h=p[at]/2
    while lo>0 and p[lo-1]>=h:lo-=1
    while hi<len(p)-1 and p[hi+1]>=h:hi+=1
    if not lo or hi==len(p)-1:return np.nan
    return spacing*(hi-lo+(p[lo]-h)/(p[lo]-p[lo-1])+(p[hi]-h)/(p[hi]-p[hi+1]))
def unit(x):return x/np.linalg.norm(x)
def solve(f):
    ring.table=database
    dx=2.5
    S,p,U,a=fields(22,f,dx,return_field=True)
    crop=(abs(p[:,0])<190)&(abs(p[:,1])<135)
    p=p[crop];U=U[crop];a=a[crop]
    C=U.conj().T@U/len(U)
    k=f*2*np.pi/299.792458
    rows=[];maps={}
    for name,t in [('lung',[80,10]),('heart',[-25,27.5]),('central',[0,0])]:
        r=np.linalg.norm(p-t,axis=1)
        idx=r.argmin()
        h=U[idx].conj()
        for method,w in [('air',np.exp(-1j*k*np.linalg.norm(sites(22)-t,axis=1))),('phase',np.exp(1j*np.angle(h))),('pc',h),('reg',np.linalg.solve(C+.05*np.eye(64)*np.trace(C).real/64,h))]:
            v=abs(U@unit(w))**2
            peak=v.argmax()
            rows.append([f,name,method,*p[peak],r[peak],10*np.log10(v[idx]/v.max()),10*np.log10(v[idx]/v[r>60].mean()),10*np.log10(v[idx]/(np.linalg.norm(h)**2))])
            maps[name+method]=v.astype('f')
    np.savez_compressed(tmp/f'fields{f}.npz',p=p,U=U.astype('F'),a=a,S=S,**maps)
    print(f,rows[2],flush=True)
    return rows
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    for f in [.65,.915]:assert np.allclose(database()[f],ring.table()[f])
    with ProcessPoolExecutor(max_workers=2) as pool,(out/'slice.csv').open('w') as h:
        w=csv.writer(h);w.writerow(['GHz','target','method','peak_x_mm','peak_y_mm','miss_mm','target_vs_max_dB','target_vs_mean_outside60mm_dB','target_vs_optimal_dB'])
        for rows in pool.map(solve,[.256,.512,.65,.915]):w.writerows(rows);h.flush()
