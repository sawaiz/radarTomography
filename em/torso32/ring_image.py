"""Common-window vector matched-field images. No tissue labels or insert coordinates enter the fit."""
from pathlib import Path
import argparse,json
import numpy as np
from sweep import H,V

AXES=np.stack([H,V],axis=1)
OUT=Path('results/tomography/overnight')
grid=np.arange(-200,201,10)
xyz=np.stack(np.meshgrid(grid,grid,grid,indexing='ij'),axis=-1).reshape(-1,3)
norm=np.linalg.norm


def channels(data,tx):
    # Expand missing self-receptions to zeros. Rows are RX, columns are TX.
    b=np.zeros((len(tx)*2,256,2),complex)
    for i,t in enumerate(tx):
        b[2*i:2*i+2,np.arange(256)!=t]=data[2*i:2*i+2]
    return b.reshape(len(tx)*2,-1).T


def steering(points,nodes):
    r=points[:,None,:]-nodes
    dist=norm(r,axis=-1)
    unit=r/dist[:,:,None]
    proj=AXES[None]-unit[:,:,None,:]*np.einsum('ijk,jlk->ijl',unit,AXES)[:,:,:,None]
    return dist.astype('f'),proj.astype('f')


def migrate(data,tx,nodes,freq,pol=None):
    # Phase-conjugate field for each vector component. Accumulate power across
    # correlated frequencies. No material model or separate travel-time fit.
    idx=(tx[:,None]*2+np.arange(2)).ravel()
    out=np.zeros((len(data),len(xyz)))
    for start in range(0,len(xyz),2048):
        pts=xyz[start:start+2048]
        d,p=steering(pts,nodes)
        if pol is not None:
            p[:,:,1-pol,:]=0
        p=p/d[:,:,None,None]
        p=p.reshape(len(d),512,3)
        scale=np.sqrt((p*p).sum((1,2))*(p[:,idx]**2).sum((1,2)))
        for fi,f in enumerate(freq):
            phase=np.exp((2j*np.pi*f/299.792458)*d)
            g=(p.reshape(len(d),256,2,3)*phase[:,:,None,None]).transpose(0,3,1,2).reshape(-1,512)
            gt=g[:,idx]
            for scene,a in enumerate(data):
                mat=channels(a[:,fi],tx).astype('complex64')
                score=((g@mat)*gt).reshape(len(d),-1).sum(1)/scale
                out[scene,start:start+len(d)]+=abs(score)**2
    return np.sqrt(out/len(freq)).reshape(len(data),len(grid),len(grid),len(grid))


def rust_data(root,nodes,tx,t,freq,cast=True):
    fields=[]
    for n in tx:
        for pol in 'HV':
            for state in ('empty','torso','insert'):
                with np.load(root/f'{n}{pol}_{state}'/'samples.npz') as d:
                    np.testing.assert_array_equal(d['nodes'],nodes)
                    np.testing.assert_allclose(d['time_s'][:len(t)],t,rtol=1e-7,atol=1e-18)
                    sample=d['field'][:,:len(t)]
                    if cast:
                        sample=sample.astype('f')
                    fields.append(np.einsum('ft,rtp->frp',np.exp(-2j*np.pi*1e9*np.outer(freq,t))*np.mean(np.diff(t)),sample))
    e,b,i=np.array(fields).reshape(-1,3,len(freq),255,2).transpose(1,0,2,3,4)
    return np.stack([e,b-e,i-b])


def metrics(im):
    peak=xyz[np.argmax(im)]
    return dict(peak_mm=peak.tolist(),maximum=float(im.max()))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('matrix',type=Path)
    parser.add_argument('--rust',type=Path)
    parser.add_argument('--out',type=Path,default=OUT)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    with np.load(args.matrix) as d:
        data=d['data'].astype(complex)
        tx,nodes,t,freq=(d[x] for x in ['tx','nodes','time_s','freq'])
    info=dict(samples=len(t),end_ns=float(t[-1]*1e9),GHz=freq.tolist())
    if args.rust:
        pos=np.flatnonzero((tx>=128)&(tx<160))
        tx=tx[pos]
        data=data[:,(pos[:,None]*2+np.arange(2)).ravel()]
        alt=rust_data(args.rust,nodes,tx,t,freq)
        with np.load(args.rust/'128H_empty'/'samples.npz') as r:
            tlong=r['time_s']
        longer=rust_data(args.rust,nodes,tx,tlong,freq)
        raw=rust_data(args.rust,nodes,tx,t,freq,False)
        info['rust_rounding_relative_error']=[float(norm(a-b)/norm(b)) for a,b in zip(alt,raw)]
        info['rust_long_change_dB']=float(20*np.log10(norm(longer[2])/norm(longer[1])))
        info['rust_short_change_dB']=float(20*np.log10(norm(alt[2])/norm(alt[1])))
        info['long_end_ns']=float(tlong[-1]*1e9)
        # Only the empty scene is used to calibrate each solver's excitation.
        for j in range(len(freq)):
            a,b=alt[0,:,j],data[0,:,j]
            alt[:,:,j]*=np.vdot(a,b)/np.vdot(a,a)
        info['complex_relative_error']=dict(zip(['empty','scatter','insert_delta'],
            [float(norm(a-b)/norm(b)) for a,b in zip(alt,data)]))
        scene=np.concatenate([data[1:],alt[1:],longer[1:]])
        key='comparison'
    else:
        az=np.arctan2(nodes[:,1],nodes[:,0])
        separation=np.array([np.arccos(np.clip(np.cos(np.delete(az,n)-az[n]),-1,1)) for n in tx])
        mask=np.repeat(separation,2,axis=0)[:,None,:,None]
        # Angular subsets are proxies. Every path includes multipath scattering.
        scene=np.concatenate([data[1:],data[1:]*(mask<=np.pi/3+1e-6),data[1:]*(mask>=np.pi*2/3-1e-6)])
        key='full'
    info['tx']=tx.tolist()
    info['change_vs_scatter_dB']=float(20*np.log10(norm(data[2])/norm(data[1])))
    images=migrate(scene,tx,nodes,freq)
    info['maps']=[metrics(im) for im in images]
    if args.rust:
        info['image_correlation']=[float(np.corrcoef(a.ravel(),b.ravel())[0,1]) for a,b in zip(images[:2],images[2:4])]
        info['rust_window_correlation']=[float(np.corrcoef(a.ravel(),b.ravel())[0,1]) for a,b in zip(images[2:4],images[4:])]
    info['insert_peak_offset_mm']=[float(norm(xyz[np.argmax(a)]-[79,12,0])) for a in images[1::2]]
    np.savez_compressed(args.out/(key+'.npz'),grid=grid,images=images)
    (args.out/(key+'.json')).write_text(json.dumps(info,indent=2,allow_nan=False)+'\n')
    print(info)
if __name__=='__main__':
    main()
