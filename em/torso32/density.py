"""Eight-level attenuation inversion and phase-stepped synthetic interference."""
import json,sys
from pathlib import Path
import numpy as np
from scipy import sparse
from scipy.ndimage import laplace, map_coordinates
from ring_image import OUT

# Unknowns on 15 planes, including the seven intermediate heights.
axes=[np.arange(-200,201,20),np.arange(-200,201,20),np.arange(-196,197,28)]
shape=tuple(map(len,axes))
pos=np.stack(np.meshgrid(*axes,indexing='ij'),axis=-1)
def rays(a,b):
    """Trilinear line integrals in 100 mm units. Sample at intervals below 9 mm."""
    pieces=96
    start=pos[0,0,0]
    spacing=np.array([20,20,28])
    step=np.linalg.norm(b-a,axis=1)/(100*pieces)
    mat=sparse.csr_matrix((len(a),np.prod(shape)))
    for l in range(0,pieces,12):
        t=(np.arange(l,l+12)+.5)/pieces
        coords=(a[:,None,:]+t[None,:,None]*(b-a)[:,None,:]-start)/spacing
        lower=np.floor(coords).astype(int)
        frac=coords-lower
        rows,cols,vals=[],[],[]
        for corner in np.ndindex(2,2,2):
            ijk=lower+corner
            valid=((ijk>=0)&(ijk<shape)).all(-1)
            row,col=np.nonzero(valid)
            rows.append(row)
            cols.append(np.ravel_multi_index(ijk[valid].T,shape))
            vals.append(np.where(corner,frac[valid],1-frac[valid]).prod(1)*step[row])
        mat+=sparse.coo_matrix((np.concatenate(vals),(np.concatenate(rows),np.concatenate(cols))),shape=mat.shape).tocsr()
    return mat


def invert(a,b):
    """Projected accelerated gradient, fixed smoothness, scaled for path count."""
    scale=len(b)/5000
    # Positive row-sum bound on the data term plus a 6-neighbor Laplacian.
    lip=(a.T@(a@np.ones(a.shape[1]))).max()/scale+12*.4+.02
    x=np.zeros(shape)
    y=x.copy()
    for it in range(180):
        grad=(a.T@(a@y.ravel()-b)).reshape(shape)/scale-.4*laplace(y)+.02*y
        nxt=np.maximum(y-grad/lip,0)
        y=nxt+(nxt-x)*it/(it+3)
        x=nxt
    return x


def visibility(x,y):
    # Each P is computed separately on every frequency and polarimetric channel.
    # Equal total input power, known phase shifts. The DC term cancels.
    def power(phase):
        return np.abs(x+phase*y)**2/2
    real=power(1)-power(-1)
    imag=power(1j)-power(-1j)
    return np.sqrt(np.sum(real**2+imag**2,axis=1))


def reference():
    """Sample the phantom on voxel centers for scoring only, following CSX priorities."""
    from native import add_torso
    from xml.etree.ElementTree import Element
    from matplotlib.path import Path as Polygon
    data=np.load(Path(__file__).with_name('materials.npz'))
    objects=Element("Properties")
    add_torso(objects,data,'low')
    labels=np.zeros(shape,int)
    priority=np.full(shape,-1)
    for n,obj in enumerate(objects):
        for slab in obj.find("Primitives"):
            z=float(slab.get("Elevation"))
            height=float(slab.get("Length"))
            level=int(slab.get("Priority"))
            xy=Polygon([(float(v.get("X1")),float(v.get("X2"))) for v in slab])
            footprint=xy.contains_points(pos[:,:,0,:2].reshape(-1,2)).reshape(shape[:2])
            mask=footprint[:,:,None]&(pos[...,2]>=z)&(pos[...,2]<z+height)&(level>=priority)
            labels[mask]=n
            priority[mask]=level
    return data['low'][labels,1]


def run(matrix, pol=None, *, output=None):
    out=output or (OUT if pol is None else OUT/("fixed_"+pol))
    out.mkdir(parents=True,exist_ok=True)
    d=np.load(matrix)
    tx=d['tx']
    nodes=d['nodes']
    keys=np.repeat(tx,255)
    rx=np.array([np.delete(np.arange(256),s) for s in tx]).ravel()
    def flat(z):
        channels=z.reshape(len(tx),2,-1,255,2).transpose(0,3,1,2,4)
        if pol is not None:
            i="HV".index(pol)
            channels=channels[:,:,i,:,i]
        return channels.reshape(len(rx),-1)
    e,s,_=map(flat,d['data'].astype(complex))
    b=e+s
    amp=lambda z:np.linalg.norm(z,axis=1)
    attenuation=np.log(amp(e)/amp(b))
    angle=np.angle(nodes[:,0]+1j*nodes[:,1])
    sep=np.arccos(np.clip(np.cos(angle[keys]-angle[rx]),-1,1))
    far=sep>=2*np.pi/3-1e-6
    near=sep<=np.pi/3+1e-6
    k,r=keys[far],rx[far]
    direct=rays(nodes[k],nodes[r])
    lengths=np.abs(k//32-r//32)
    same=lengths==0
    # Exactly one cyclic pair per receiver/link. Adjacent sorted transmitters
    # from different layers are interleaved before pairing.
    pairs=[]
    for j in range(256):
        ids=np.flatnonzero(r==j)
        ids=ids[np.lexsort((k[ids]//32,k[ids]%32))]
        pairs.extend(zip(ids,np.roll(ids,-1)))
    u,v=np.array(pairs).T
    def fringe(z):
        return visibility(z[far][u],z[far][v])
    vis=.5*np.log(fringe(e)/fringe(b))
    if not np.isfinite(vis).all():raise ValueError('Null pair visibility')
    pair_matrix=(direct[u]+direct[v])*.5
    # Independent receiver holdout, with the same split for the two members of a pair.
    test=(r%32+3*(r//32))%5==0
    train=(~test)&((k%32+3*(k//32))%5!=0)
    cross=~same
    maps={}
    report={"polarization":pol or "dual",'paths':len(rx),'same_side':int(near.sum()),'opposite_side':len(k),
            'opposite_cross_level':int((~same).sum()),'opposite_same_level':int(same.sum()),
            'cross_level_tx_pairs':int((k[u]//32!=k[v]//32).sum()),
            'phase_pairs':len(u),'heldout_links':int(test.sum()),'fits':{}}
    obs=attenuation[far]
    for key,a,y,mask in [('transmission',direct,obs,train),
                        ('in_plane',direct[same],obs[same],train[same]),
                        ('cross_only',direct[cross],obs[cross],train[cross]),
                        ('interference',pair_matrix,vis,train[u]&train[v])]:
        predicted=invert(a[mask],y[mask])
        estimate=direct[test]@predicted.ravel()
        error=estimate-obs[test]
        maps[key]=invert(a,y)
        report['fits'][key]={'holdout_rmse':float(np.sqrt(np.mean(error**2))),
            'corr':float(np.corrcoef(estimate,obs[test])[0,1]),
            'peak':float(maps[key].max())}
    # Same-side rays do not pass through the center. Use the coherent field
    # reconstruction for those links, without treating reflection as extinction.
    if pol is None:
        with np.load(out/'full.npz') as full:
            reflection=full['images'][2]
    else:
        from ring_image import migrate
        i_pol="HV".index(pol)
        fields=np.zeros_like(d['data'][1])
        fields[i_pol::2,:,:,i_pol]=(s*near[:,None]).reshape(len(tx),255,-1).transpose(0,2,1)
        reflection=migrate([fields],tx,nodes,d['freq'],i_pol)[0]
    maps['reflection']=map_coordinates(reflection,(pos/10+20).transpose(3,0,1,2),order=1)
    # Evaluation only. Neither the ellipse nor tissue labels enter the inversion.
    inside=(pos[...,0]/160)**2+(pos[...,1]/110)**2<=1
    truth=reference()
    for name,x in maps.items():
        ref=x/x.max()
        report.setdefault('shape_checks',{})[name]=dict(
            internal_conductivity_corr=float(np.corrcoef(ref[inside],truth[inside])[0,1]),
            envelope_correlation=float(np.corrcoef(inside.ravel(),ref.ravel())[0,1]),
            inside_outside=float(ref[inside].mean()/ref[~inside].mean()),
            vertical_variation=float(np.std(ref,axis=-1).mean()))
    report['map_correlation']=float(np.corrcoef(maps['transmission'].ravel(),maps['interference'].ravel())[0,1])
    # Cross-layer coupling measured before inversion, aggregated over all frequencies.
    table=np.empty((8,8))
    for h,j in np.ndindex(8,8):
        m=(keys//32==h)&(rx//32==j)&far
        table[h,j]=np.median(attenuation[m])*20/np.log(10)
    np.savetxt(out/'layer_loss_db.csv',table,delimiter=',',fmt='%.4f')
    report['median_opposite_dB_by_level_separation']=[float(np.median(obs[lengths==j])*20/np.log(10)) for j in range(8)]
    np.savez_compressed(out/'density.npz',x=axes[0],y=axes[1],z=axes[2],conductivity=truth,**maps)
    (out/'density.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(report)
if __name__=='__main__':
    run(Path(sys.argv[1]),*sys.argv[2:])
