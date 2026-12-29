"""Known-background differential point scan of 32 sequential transmitters and 32 other receiving ports."""
from phase_ring import *
from scipy.linalg import svd
from scipy.stats import rankdata
from scipy.special import hankel1
from scipy.ndimage import gaussian_filter
def scan(f):
    ring.table=database
    row=22;dx=2.5
    v=np.load(tmp/f'fields{f}.npz')
    p=v['p'];mask=(abs(p[:,0])<157)&(abs(p[:,1])<110)
    p=p[mask];U=v['U'][mask]
    X=U[:,::2];Y=U[:,1::2]
    X=X/np.linalg.norm(X,axis=1,keepdims=True)
    Y=Y/np.linalg.norm(Y,axis=1,keepdims=True)
    def block(a):return a[::2,1::2]
    s=block(v['S'])
    sx=block(fields(row,f,dx,shift=1))-s
    sy=block(fields(row,f,dx,shift_y=1))-s
    # Eliminate gain drift to first order by least-squares projection using the full direct+scattered response.
    d=cdist(sites(row)[::2],sites(row)[1::2])
    baseline=s+.25j*hankel1(0,2*np.pi*f*d/299.792458)
    obj=[]
    for basis in [sx,sy]:obj.append(basis.ravel())
    for i in range(32):
        g=np.zeros_like(baseline);g[i,:]=baseline[i,:];obj.append(g.ravel())
        if i<31:
            g=np.zeros_like(baseline);g[:,i]=baseline[:,i];obj.append(g.ravel())
    Q=np.linalg.qr(np.array(obj).T,mode='reduced')[0]
    def clean(r):
        a=r.ravel()
        return (a-Q@(Q.conj().T@a)).reshape(s.shape)
    def image(r):
        return abs(((X.conj()@r)*Y.conj()).sum(1))
    def dort(r):
        a,b,c=np.linalg.svd(r,full_matrices=False)
        return abs(X.conj()@a[:,0])*abs(Y.conj()@c[0])
    def maps(r):
        filtered=clean(r)
        return {'matched':image(r),'projected':image(filtered),'rank1':dort(filtered)}
    # independent forward mesh and displacement
    h=2.
    orig=block(fields(row,f,h))
    def forward(change=None):
        return block(fields(row,f,h,change=change,shift=-.6,shift_y=.8))-orig
    drift=forward()
    rows=[];pictures={}
    for t,(x,y) in enumerate([(80,10),(-71,-14),(65,-24),(100,20)]):
        def change(xx,yy,a):
            a[((xx-x)**2+(yy-y)**2<225)&(a==66)]=74
            return a
        loaded=forward(change)
        dist=np.linalg.norm(p-[x,y],axis=1)
        for trial in range(8):
            rng=np.random.default_rng(2029+trial)
            def error():
                gains=(1+.001*rng.normal(size=64))*np.exp(1j*np.deg2rad(.1)*rng.normal(size=64))
                sigma=10**((-174+10*np.log10(32/.001)+8-15)/20)*4*np.pi*d*f/299.792458
                return baseline*(np.outer(gains[::2],gains[1::2])-1+sigma*(rng.normal(size=d.shape)+1j*rng.normal(size=d.shape)))
            noise=error()-error()
            blank=maps(drift+noise)
            for method,a in maps(loaded+noise).items():
                ratio=20*np.log10(a.max()/blank[method].max())
                rows.append([f,x,y,trial,method,dist[a.argmax()],ratio])
                if t==trial==0:pictures.update({method:a,method+'_null':blank[method]})
    np.savez(tmp/f'scan_{f}.npz',p=p,**pictures)
    print(f,'done',flush=True)
    return rows
if __name__=='__main__':
    with (out/'scan.csv').open('w') as h:
        w=csv.writer(h);w.writerow(['GHz','x_mm','y_mm','trial','method','miss_mm','peak_vs_null_dB'])
        for f in [.256,.512,.65,.915]:w.writerows(scan(f));h.flush()
