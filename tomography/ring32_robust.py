"""New locations, different forward mesh and a motion perturbation not used to build the templates."""
from ring32_band import *
def robustness(f):
    def solve(dx,**kw):return fields(row,f,dx,**kw)
    ref,p,u,a=solve(2.5,return_field=True)
    m=masks(row)[2]
    B=np.stack([(solve(2.5,shift=1)-ref)[m],(solve(2.5,shift_y=1)-ref)[m]],1)
    proj=np.linalg.pinv(np.r_[B.real,B.imag])
    fine=solve(1.75)
    motion=solve(1.75,shift=-.6,shift_y=.8)-fine
    _,g=acquire(fine,row,f)
    d=cdist(sites(row),sites(row))+np.eye(64)
    thermal=10**((-174+10*np.log10(3*2048/.001)+8-15)/20)*4*np.pi*d*f/299.792458
    ids=np.where((abs(p[:,0])<157)&(abs(p[:,1])<108))[0][::3]
    U=u[ids].conj().astype('F')
    norm=(abs(U)**2).sum(1)
    def peak(y):
        v=y[m]
        mat=np.zeros_like(y);mat[m]=v-B@(proj@np.r_[v.real,v.imag])
        image=abs(((U@mat.astype('F'))*U).sum(1))/norm
        return p[ids[image.argmax()]],image.max()
    results=[]
    for x0,y0 in [(-71,-14),(65,-24),(100,20)]:
        def change(x,y,a):
            b=a.copy();b[((x-x0)**2+(y-y0)**2<=225)&(a==66)]=74
            return b
        inc=solve(1.75,shift=-.6,shift_y=.8,change=change)-fine
        for i in range(10):
            rng=np.random.default_rng(335+i)
            def residual():
                gain=(1+.001*rng.normal(size=(64,1)))*np.exp(1j*np.deg2rad(.1)*rng.normal(size=(64,1)))
                return (g+fine)*(gain*gain.T-1)+thermal*g*(rng.normal(size=g.shape)+1j*rng.normal(size=g.shape))
            err=residual()-residual()
            pos,signal=peak(inc+err)
            _,blank=peak(motion+err)
            results.append([f,x0,y0,i,np.linalg.norm(pos-[x0,y0]),20*np.log10(signal/blank)])
    return results
if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=2) as pool,(out/'robust.csv').open('w') as h:
        w=csv.writer(h);w.writerow(['GHz','x_mm','y_mm','repeat','peak_miss_mm','peak_vs_null_dB'])
        for rows in pool.map(robustness,[.65,.915,2.437]):
            w.writerows(rows);h.flush();print(rows[0][0],np.median(np.array(rows)[:,4:],axis=0),flush=True)
