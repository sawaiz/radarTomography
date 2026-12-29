from ring32_inverse import *
from scipy.ndimage import binary_erosion
from scipy.stats import spearmanr
x=np.arange(-550,551,10);y=np.arange(-230,231,10)
X,Y=np.meshgrid(x,y)
pixels=np.c_[X.ravel(),Y.ravel()]
def slice_wave(row,skip):
    xy=sites(row);sub=np.arange(0,64,1+skip)
    i,j=np.triu_indices(64,1)
    if skip:
        use=(i%2==0)&(j%2==0);i=i[use];j=j[use]
    d=cdist(pixels,xy)
    powers=[];loss=[];mat=[]
    for f,dx in [(2.437,2.5),(5.18,1.5)]:
        s=np.load(work/f'wave_{row}_{f}_{dx}.npy')
        iq,g=acquire(s,row,f)
        loss.append((-np.log(np.maximum(.01,abs(iq[i,j]/g[i,j])))).clip(0,3))
        # Only same-side pairs at 11.25 to 90 degrees. No shape mask.
        w=np.exp(-2j*np.pi*f*d/299.792458).astype('F')[:,sub]
        ss=((iq-g)*masks(row)[1])[np.ix_(sub,sub)].astype('F')
        b=abs(((w@ss)*w).sum(1))**2/(np.sum(abs(ss)**2)+1e-20)
        powers.append(b.reshape(X.shape))
        mat.append(iq.astype('F'))
    ref=gaussian_filter(np.mean(powers,0),.77)
    # Independent transmission-only check from total complex fields, including scattering.
    # Convert calibrated amplitude to a nonnegative shadow sinogram and invert it.
    n=155
    d=xy[j]-xy[i]
    q=xy[i,None]+((np.arange(n)+.5)/n)[None,:,None]*d[:,None]
    coords=np.rint((q-[x[0],y[0]])/10).astype(int)
    r,c=np.where(((coords>=0)&(coords<[len(x),len(y)])).all(2))
    pos=coords[r,c]
    A=sparse.csr_matrix((np.linalg.norm(d[r],axis=1)/n,(r,pos[:,1]*len(x)+pos[:,0])),shape=(len(i),X.size))
    v=np.zeros(X.size);a=np.maximum(A.sum(0).A1,10);b=np.maximum(A.sum(1).A1,10)
    for _ in range(24):
        v+=1.5*(A.T@((np.mean(loss,0)-A@v)/b))/a
        v=gaussian_filter(v.clip(0).reshape(X.shape),.69).ravel()
    return ref,v.reshape(X.shape),np.array(mat)
def evaluate(p,m):
    return auc(p,m),auc(p.max(1),m.any(1)),auc(p.max(2),m.any(2)),np.sum((p>.35*p.max())&m)/np.sum((p>.35*p.max())|m)
def images(skip):
    labels=np.stack([body(X,Y,z) for z in levels])
    m=(labels!=5)
    tx=np.stack([tx_interp(i,X,Y,skip) for i in range(32)])
    r,w,iq=map(np.stack,zip(*(slice_wave(i,skip) for i in range(32))))
    if not skip:np.savez_compressed(out/'ring_iq.npz',iq=iq,xyz_mm=nodes,frequencies_GHz=[2.437,5.18])
    def norm(a):return np.clip(a/np.percentile(a,99.8),0,1)
    t=norm(tx);r=norm(r);w=norm(w)
    # Reflections emphasize interfaces, so retain attenuation for the interior
    blend=.5*t+.5*r
    joint=t*(.80+.20*r)+.1*w
    maps=dict(transmission=t,reflection=r,wave_shadow=w,blend=blend,joint=joint)
    rows=[]
    for key,v in maps.items():
        vals=evaluate(v,m)
        print(skip,key,np.round(vals,3),flush=True)
        rows.append([64//(1+skip),key,*vals])
    np.savez_compressed(out/f'volume_{64//(1+skip)}.npz',labels=labels,x=x,y=y,z=levels,**{k:a.astype('f') for k,a in maps.items()})
    return rows
def internals():
    with (out/'inverse.csv').open('w') as h:
        w=csv.writer(h)
        w.writerow(['row','data','selected_step','initial_validation_error','selected_validation_error','initial_core_MAE','selected_core_MAE','core_rank_correlation'])
        for row in [22,18,29,9]:
            for mode,name in enumerate(['opposite','local','all']):
                v=np.load(work/f'inv_{row}_{mode}.npz')
                xx,yy=np.meshgrid(v['x'],v['y'],indexing='ij')
                a=body(xx,yy,levels[row])
                core=distance_transform_edt(a!=5)*2.5>24
                target=table()[2.437][a].real
                mae=lambda arr:abs(arr-target)[core].mean()
                w.writerow([row,name,v['best'],v['scores'][0,1],v['scores'][v['best'],1],mae(v['first']),mae(v['estimate']),spearmanr(v['estimate'][core],target[core]).statistic])
if __name__=='__main__':
    with (out/'metrics.csv').open('w') as file:
        w=csv.writer(file);w.writerow(['sites_per_row','mode','voxel_AUC','front_AUC','side_AUC','IoU_at_35pct'])
        for skip in [0,1]:w.writerows(images(skip))
    internals()
