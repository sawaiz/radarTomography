"""In-phase, power-normalized circular TX groups with half-duplex receiver masks."""
import csv
import numpy as np
from .a16_bones import out,dest,off,valid,nodes,trace,start,end,run
from .a16_arm import freqs
md=dest/'multi'
md.mkdir(exist_ok=True)
def mix(a,n):
    # f, TX pol, TX row, around-ring slot, RX port
    b=a.reshape(12,2,8,16,256)
    return (sum(np.roll(b,-j,axis=3) for j in range(n))/np.sqrt(n)).reshape(a.shape).astype('F')

def fuse(first,second,n):
    # For each RX, solve the two stacked sweeps against independent receiver
    # noise. Sixteen unknown TX positions per row. Mask all active TX devices.
    w=sum(np.roll(np.eye(16),j,axis=1) for j in range(n))/np.sqrt(n)
    out=np.zeros_like(first)
    for row in range(8):
        for j in range(-1,16):
            rx=np.where(np.arange(128)//16!=row)[0] if j==-1 else np.array([16*row+j])
            rx=np.r_[rx,rx+128]
            keep=np.arange(16)!=j
            patterns=w[:,j]==0 if j>=0 else np.ones(16,bool)
            m=np.vstack([np.eye(16)[keep][:,keep],w[patterns][:,keep]])
            pinv=np.linalg.pinv(m).astype('f')
            for pol in range(2):
                base=128*pol+16*row
                y=np.concatenate([first[:,base+np.where(keep)[0][:,None],rx],
                                  second[:,base+np.where(patterns)[0][:,None],rx]],axis=1)
                out[:,base+np.where(keep)[0][:,None],rx]=pinv@y
    return out

def main():
    raw=dict(np.load(out/'rf.npz'))
    d=raw['empty']
    noise=raw['noise']
    loaded=np.load(out/'shadow_rf.npz')['loaded']-noise
    scatter=raw['clean_lossy']
    gain=np.divide(raw['lossy']-noise,d+scatter,out=np.ones_like(d),where=abs(d+scatter)>1e-14)
    direct=np.divide(loaded,gain,out=np.zeros_like(d),where=abs(gain)>1e-10)-scatter
    floor=np.linalg.norm(d[:,valid],axis=1)[:,None,None]*10**(-50/20)/np.sqrt(valid.sum())
    rng=np.random.default_rng(12816)
    extra=((rng.normal(size=d.shape)+1j*rng.normal(size=d.shape))*floor/np.sqrt(2)).astype('F')
    az=np.arctan2(nodes[:,1],nodes[:,0])
    results=[]
    for n in [1,2,4,8]:
        print('simultaneous',n,flush=True)
        tx=(np.arange(128)[:,None]//16*16+(np.arange(128)[:,None]+np.arange(n))%16)
        mask=np.ones((128,128),bool)
        mask[np.arange(128)[:,None],tx]=False
        keep=np.tile(mask,(2,2))
        assert keep.sum()==4*128*(128-n)
        center=np.angle(np.exp(1j*az[tx]).mean(1))
        angle=np.abs(np.angle(np.exp(1j*(az[None,:]-center[:,None]))))
        h=mix(direct,n)*keep
        s=mix(scatter,n)*keep
        field=h+s
        power=(mix(abs(direct+scatter)**2,n).real/np.sqrt(n))*keep
        shot=(mix(loaded,n)+extra)*keep
        scshot=(mix(raw['lossy']-noise,n)+extra)*keep
        empty=mix(d,n)*keep
        assert np.allclose(mix(direct+scatter,n)*keep,field,atol=2e-8)
        assert not np.any(shot[:,~keep])
        assert np.allclose(fuse(d,empty,n),d,atol=1e-7)
        np.savez_compressed(md/f'tx{n}.npz',tx=tx,rx_mask=mask,empty=empty,received=shot,
                            scatter=s,transmitted=h,incoherent_power=power)
        for label,sl in [('low',slice(5)),('high',slice(5,None))]:
            for sector,select in [('near',angle<=np.pi/4),('opposite',angle>=3*np.pi/4),
                                  ('side',(angle>np.pi/4)&(angle<3*np.pi/4)),('all',angle>=0)]:
                m=np.tile(select&mask,(2,2))
                a,b=h[sl][:,m],s[sl][:,m]
                p=power[sl][:,m]
                ref=np.mean(abs(d[sl][:,valid])**2)
                db=lambda x:10*np.log10(x/ref)
                good=p>ref*1e-5
                q=10*np.log10(abs(a+b)[good]**2/p[good])
                results.append([n,label,sector,m.sum(),db(np.mean(abs(a)**2)),db(np.mean(abs(b)**2)),
                                db(np.mean(abs(a+b)**2)),*np.percentile(q,[10,50,90]),np.mean(q<-6)])
        source=md/f'fused{n}'
        source.mkdir(exist_ok=True)
        np.savez(source/'rf.npz',empty=d,lossy=fuse(raw['lossy'],scshot,n))
        np.savez(source/'shadow_rf.npz',loaded=fuse(loaded+noise,shot,n))
    with open(md/'interference.csv','w') as f:
        writer=csv.writer(f)
        writer.writerow(['n','band','sector','links_per_tone','through_dB','scattered_dB','total_dB',
                         'interference_p10_dB','median_dB','p90_dB','fraction_below_minus6'])
        writer.writerows(results)
    A=trace(start,end)
    for n in [1,2,4,8]:
        run('extra'+str(n),md/f'fused{n}',A,combined_only=True)
if __name__=='__main__':main()
