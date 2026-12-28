"""Large 32 x 8 chest phantom. Fast transmission, stratified attenuation and focusing."""
import csv,json
from pathlib import Path
import numpy as np
from scipy import sparse
from scipy.ndimage import map_coordinates,gaussian_filter
from scipy.optimize import minimize
from .focus_array import positions,folder,pattern,freqs,C_MM_GHZ
from .body import TISSUE_PROPERTIES

out=folder/'torso'
out.mkdir(exist_ok=True)
nodes=positions('wide')
i,j=np.triu_indices(256,1)
names=['Air','Skin','Fat','Muscle','Inflated lung','Heart muscle','Blood','Cortical bone','Cancellous bone',
       'Cartilage','Spinal cord','CSF','Esophagus','Liver','Trachea','Vessel wall','Diaphragm']
rows=[108,88,47,74,66,52,7,12,11,22,94,24,33,63,107,10,29]
def database():
    # IT'IS Foundation materialparameterdatabasecurrent20240604, sheet 1.
    file=out/'dielectrics.csv'
    if Path('build/focusitis.json').exists():
        d=json.load(open('build/focusitis.json'))
        with open(file,'w') as stream:
            w=csv.writer(stream)
            w.writerow(['GHz','tissue','source_row','epsilon_r','conductivity_S_m'])
            for f in freqs:
                omega=2*np.pi*f*1e9
                for name,r in zip(names,rows):
                    v=np.array([float(d['A'+col+str(r)]) for col in 'BCDEFGHIJKLMNO'])
                    z=v[0]+1j*v[7]/(omega*8.8541878128e-12)
                    for k,u in zip([1,4,8,11],[1e-12,1e-9,1e-6,1e-3]):
                        z+=v[k]/(1+(-1j*omega*v[k+1]*u)**(1-v[k+2]))
                    w.writerow([f,name,r,z.real,z.imag*omega*8.8541878128e-12])
    values=np.array([[float(r['epsilon_r']),float(r['conductivity_S_m'])] for r in csv.DictReader(open(file))]).reshape(12,-1,2)
    assert np.allclose(values[2,:9],list(TISSUE_PROPERTIES.values()),atol=.003)
    return values[:,:,0]+1j*values[:,:,1]/(2*np.pi*freqs[:,None]*1e9*8.8541878128e-12)

def anatomy(x,y,z):
    # A stylised, vertically varying extension of the project thoracic model.
    x,y,z=np.broadcast_arrays(x,y,z)
    a=np.zeros(x.shape,'B')
    def oval(cx,cy,w,h):
        return ((x-cx)/w)**2+((y-cy)/h)**2
    W=160+10*np.sin(z/100);H=110+5*np.sin(z/90)
    for r,k in [(0,1),(2.5,2),(19,3),(32,2)]:
        a[oval(0,0,W-r,H-r)<1]=k
    core=oval(0,0,W-31,H-31)<1
    def mark(mask,k):a[mask&core]=k
    for side in (-1,1):
        mark(oval(71*side,0,53,66)+((z-23)/154)**2<1,4)
        for cx,cy,r in [(62,28,4),(86,12,3),(68,-24,3)]:
            mark((oval(side*cx,cy,r,r)<1)&(a==4),6)
    mark(oval(-16+.13*z,14,42,36)+((z+6)/68)**2<1,5)
    mark(oval(-14+.13*z,14,24,18)+((z+6)/50)**2<1,6)
    level=-107-22*((x/150)**2+(y/100)**2)
    mark(abs(z-level)<4,16)
    mark((z<level-4)&(oval(35,0,99,66)+((z+162)/105)**2<1),13)
    for cx,cy,r in [(21,-25,9),(-20,-24,8)]:
        mark(oval(cx,cy,r+2,r+2)<1,15);mark(oval(cx,cy,r,r)<1,6)
    mark(oval(0,-17,6,6)<1,12)
    mark((z>50)&(oval(0,4,11,11)<1),14)
    mark((z>50)&(oval(0,4,8,8)<1),0)
    mark(oval(0,-51,28,21)<1,7);mark(oval(0,-51,22,15)<1,8)
    mark(oval(0,-64,10,9)<1,11);mark(oval(0,-64,6,5)<1,10)
    rib=np.abs(np.hypot(x/(W-26),y/(H-26))-1)*100
    dz=abs((z-.13*y+13)%26-13)
    a[(rib/5)**2+(dz/6)**2<1]=7
    a[(rib/2.5)**2+(dz/3.5)**2<1]=8
    a[(abs(x)<33)&(abs(y-H+26)<6)&(dz<6)]=9
    a[(oval(0,H-26,15,7)<1)&(abs(z)<116)]=7
    return a

def sample_lengths(src,dst,labels,steps=300):
    delta=dst-src
    length=np.linalg.norm(delta,axis=1)
    totals=np.empty((len(src),len(names)))
    for k in range(0,len(src),1024):
        sl=slice(k,k+1024)
        points=src[sl,None]+delta[sl,None]*((np.arange(steps)+.5)/steps)[None,:,None]
        lab=map_coordinates(labels,(points/2+[90,65,100]).transpose(2,0,1),order=0)
        rr=np.arange(len(lab))[:,None]*len(names)
        totals[sl]=np.bincount((lab+rr).ravel(),minlength=len(lab)*len(names)).reshape(-1,len(names))*length[sl,None]/steps
    return totals
# Coarser grid for the blind inverse.
coords=np.moveaxis(np.mgrid[-20:21,-16:17,-20:21],0,-1)*10
shape=coords.shape[:3]
def matrix(src,dst):
    blocks=[]
    for k in range(0,len(src),1024):
        sl=slice(k,k+1024)
        delta=dst[sl]-src[sl]
        p=src[sl,None]+delta[:,None]*((np.arange(150)+.5)/150)[None,:,None]
        q=np.rint(p/10+[20,16,20]).astype('i')
        r,c=np.where(((q>=0)&(q<shape)).all(2))
        idx=np.ravel_multi_index(q[r,c].T,shape)
        blocks.append(sparse.coo_matrix((np.linalg.norm(delta,axis=1)[r]/150,(r,idx)),shape=(len(delta),np.prod(shape))).tocsr())
    return sparse.vstack(blocks,format='csr')

def observe(lengths,b):
    dist,h=pattern(nodes,nodes[None],b,True)
    d=np.stack([(h[p,i,j]*h[q,j,i]).sum(1)*dist[i,j] for p in (0,1) for q in (0,1)])
    d=np.r_[d,d]
    power=(d*d).sum(0)
    from .a16_bones import out as old,valid
    floor=np.linalg.norm(np.load(old/'rf.npz')['empty'][8 if b else 2])/np.sqrt(valid.sum())*10**(-50/20)*np.sqrt(2)
    rng=np.random.default_rng(1168+b)
    y=[];noise=[]
    for a in index[(freqs>4)==b]:
        def err():
            return (1+.005*rng.normal(size=(2,256)))*np.exp(1j*np.deg2rad(.5)*rng.normal(size=(2,256)))
        tx,rx=err(),err()
        drift=np.stack([tx[p,u]*rx[q,v] for u,v in ((i,j),(j,i)) for p in (0,1) for q in (0,1)])
        n=(rng.normal(size=d.shape)+1j*rng.normal(size=d.shape))*floor/np.sqrt(2)
        ratio=np.exp(lengths@a)
        y.append((d*(d*ratio*drift+n)).sum(0)/(power+1e-25))
        noise.append(floor/np.maximum(np.sqrt(power),1e-12))
    return np.array(y),np.array(noise)

def solve(A,y,noise,ids):
    # A low reading near receiver saturation is a lower bound on optical depth.
    amp=abs(y[ids]);n=noise[ids]
    usable=n<.1
    censored=amp<3*n
    scale=-index[ids,3].real[:,None]
    target=np.clip(-np.log(np.maximum(amp,3*n)),-.25,8)/scale
    w=usable/len(amp)
    soft=w*(~censored)
    bound=w*censored
    def obj(x):
        path=A@x
        r=path[None]-target
        e=soft*r+bound*np.minimum(r,0)
        reg=x.reshape(shape)
        g=(reg-gaussian_filter(reg,.85)).ravel()
        return .5*(np.sum(e*r)+400*x@g),A.T@e.sum(0)+400*g
    res=minimize(obj,np.zeros(A.shape[1]),method='L-BFGS-B',jac=True,bounds=[(0,1.3)]*A.shape[1],options=dict(maxiter=70,maxcor=5))
    print(ids,res.nit,res.fun,flush=True)
    return res.x.reshape(shape)

def main():
    global index
    dielectric=database()
    index=2j*np.pi*freqs[:,None]/C_MM_GHZ*(np.sqrt(dielectric)-1)
    x,y=np.mgrid[-90:91,-65:66]*2
    labels=np.stack([anatomy(x,y,z) for z in range(-200,201,2)],axis=2)
    print('Counts',np.bincount(labels.ravel()),flush=True)
    assert set(np.unique(labels))==set(range(len(names)))
    length=sample_lengths(nodes[i],nodes[j],labels)
    A=matrix(nodes[i],nodes[j])
    truth=anatomy(*np.moveaxis(coords,-1,0))
    central=abs(coords[...,2])<=150
    interior=central&(truth>0)
    arrays=dict(nodes=nodes,labels=labels,coarse=truth,coords=coords,names=names,freqs=freqs)
    report=[]
    for null in [False,True]:
        # Preserve envelope, fill the interior with a single material.
        l=length.copy()
        if null:
            l[:,3:]=0
            l[:,3]=length[:,3:].sum(1)
        iq,noise=[np.concatenate(a) for a in zip(observe(l,0),observe(l,1))]
        tag='_uniform' if null else ''
        arrays['ratio'+tag]=iq.astype('F')
        arrays['noise']=noise.astype('f')
        for label,ids in [('low',np.arange(5)),('high',np.arange(5,12)),('both',np.arange(12))]:
            if null and label!='both':continue
            val=solve(A,iq,noise,ids)
            arrays[label+tag]=val
            ref=(-index[ids].real/-index[ids,3,None].real).mean(0)[truth]
            def corr(mask):return np.corrcoef(val[mask],ref[mask])[0,1]
            cross=(length[:,1:].sum(1)>100)&(np.min(noise[ids],axis=0)<.1)
            frac=np.mean(np.any((abs(iq[ids])>3*noise[ids])&(noise[ids]<.1),axis=0)[cross])
            report.append([label+tag,corr(central) if not null else '',corr(interior) if not null else '',cross.sum(),frac])
            print(report[-1],flush=True)
    with open(out/'metrics.csv','w') as stream:
        writer=csv.writer(stream)
        writer.writerow(['case','r_all','r_body','qualified_chords_over_100mm','fraction_above_3x_noise_any_tone'])
        writer.writerows(report)
    np.savez_compressed(out/'torso.npz',**arrays)
if __name__=='__main__':main()
