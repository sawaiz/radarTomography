"""Synthetic adult geometry in mm. x lateral, y anterior, z vertical."""
from pathlib import Path
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu
from scipy.special import hankel1
from scipy.spatial.distance import cdist
import time,csv,json,sys
out=Path('results/tomography/ring32')
work=Path('build/ring32')
for p in [out,work]:p.mkdir(exist_ok=True,parents=True)
levels=np.linspace(-864.466558,864.466558,32)
def sites(row):
    a=2*np.pi*(np.arange(64)+.5*(row%2))/64
    return 672.60652*np.c_[np.cos(a),np.sin(a)]
nodes=np.vstack([np.c_[sites(i),np.full(64,z)] for i,z in enumerate(levels)])
tissues=[5,88,47,74,12,11,7,10,66,52,63,57,95,96,77,60,92,110,111,94,24,107,33,29,22,16,17,91,44,41,102,98,14,50,56,103,6]
def table():
    file=out/'materials.csv'
    if Path("build/focusitis.json").exists() and __name__=="__main__" and not getattr(table,"built",False):
        table.built=True
        d=json.load(open('build/focusitis.json'))
        with file.open('w') as h:
            w=csv.writer(h);w.writerow(['ITIS_row','name','GHz','epsilon_r','sigma_S_m'])
            for f in [2.437,5.18,5.805,.433,.65,.915,1.2,1.8]:
                om=2*np.pi*f*1e9*8.8541878128e-12
                for r in tissues:
                    v=np.array([float(d['A'+col+str(r)]) for col in 'BCDEFGHIJKLMNO'])
                    q=v[0]+1j*v[7]/om
                    for j,u in zip([1,4,8,11],[1e-12,1e-9,1e-6,1e-3]):
                        q+=v[j]/(1+(-1j*2*np.pi*f*1e9*v[j+1]*u)**(1-v[j+2]))
                    w.writerow([r,d['B'+str(r)],f,q.real,q.imag*om])
    e={}
    for row in csv.DictReader(file.open()):
        f=float(row['GHz']);r=int(row['ITIS_row'])
        e.setdefault(f,np.ones(120,complex))[r]=float(row['epsilon_r'])+1j*float(row['sigma_S_m'])/(2*np.pi*f*1e9*8.8541878128e-12)
    assert 52<e[2.437][74].real<54 and 11<e[2.437][74].imag<14
    return e
def body(x,y,z):
    x,y,z=np.broadcast_arrays(x,y,z)
    # layers based on signed distance to a union of ellipsoids and limb capsules
    def el(a,b,c,w,h,d):
        return ((x-a)/w)**2+((y-b)/h)**2+((z-c)/d)**2
    def cap(a,b,c,u,v,w,r,s):
        t=np.clip(((x-a)*(u-a)+(y-b)*(v-b)+(z-c)*(w-c))/((u-a)**2+(v-b)**2+(w-c)**2),0,1)
        return np.sqrt((x-a-(u-a)*t)**2+(y-b-(v-b)*t)**2+(z-c-(w-c)*t)**2)-r-(s-r)*t
    dist=np.minimum.reduce([(np.sqrt(el(0,0,*v))-1)*v[2] for v in [(342,180,122,268),(112,154,109,231),(-23,181,124,145),(522,211,96,81),(751,96,109,135)]])
    dist=np.minimum(dist,cap(0,0,537,0,0,690,64,59))
    for side in [-1,1]:
        def limb(a,b,c,u,v,w,r,s):return cap(a*side,b,c,u*side,v,w,r,s)
        for params in [(177,0,514,347,7,230,69,48),(347,7,230,447,23,14,51,33),(447,23,14,475,25,-87,32,37),(84,0,-58,125,0,-426,88,57),(125,0,-426,157,0,-783,59,37),(157,-12,-819,169,124,-842,46,36)]:
            dist=np.minimum(dist,limb(*params))
    a=np.select([dist>=0,dist>-2.7,dist>-17],[5,88,47],default=74).astype('B')
    core=dist<-7
    def setm(test,k):a[test&core]=k
    def oval(k,*args):setm(el(*args)<1,k)
    setm((dist<-33)&(abs(x)<149)&(z<490)&(z>-77),47)
    for s in (-1,1):
        oval(66,s*73,-6,374,60,72,146)
        oval(57,s*66,-40,124,31,26,55)
        oval(12,104*s,-32,-15,43,50,93)
        oval(11,104*s,-32,-15,33,41,76)
        for aa,bb,cc,uu,vv,ww,r in [(183,0,505,347,7,230,14),(341,7,230,439,23,14,9),(362,7,230,462,23,14,8),(97,0,-47,125,0,-427,18),(125,0,-427,157,0,-792,15),(148,-15,-430,177,-12,-777,8),(154,0,-806,173,104,-840,13),(440,23,14,476,25,-80,9)]:
            v=cap(aa*s,bb,cc,uu*s,vv,ww,0,0)
            setm(v<r,12);setm(v<r*.62,14)
        oval(22,125*s,24,-420,24,14,24)
        oval(98,158*s,-22,-725,9,9,63)
    oval(52,-23,27,338,50,44,70);oval(7,-22,27,340,34,26,52)
    setm((abs(z-226+18*(x/130)**2)<4)&(abs(x)<120)&(abs(y)<75),29)
    oval(95,-99,-17,168,34,34,58)
    oval(96,-53,28,166,50,38,58)
    oval(63,48,8,174,88,68,64)
    oval(50,66,49,132,14,16,29);oval(6,66,49,132,10,12,24)
    oval(77,-20,-12,115,67,18,18)
    oval(92,0,14,47,79,58,69)
    for s in [-1,1]:oval(60,s*91,20,56,19,29,81)
    oval(60,0,42,99,106,23,18)
    oval(110,0,41,-44,49,43,49);oval(111,0,41,-44,44,38,44)
    for cx,r in [(19,10),(-18,9)]:
        v=(x-cx)**2+(y+28)**2
        setm((v<(r+2)**2)&(z>0)&(z<473),10);setm((v<r*r)&(z>0)&(z<473),7)
    setm((x*x+(y+8)**2<7**2)&(z>141)&(z<639),33)
    setm((x*x+(y-12)**2<13**2)&(z>425)&(z<653),107)
    setm((x*x+(y-12)**2<9**2)&(z>425)&(z<653),5)
    oval(102,14,30,600,14,10,25);oval(102,-14,30,600,14,10,25)
    spine=(x/24)**2+((y+60)/22)**2
    setm((spine<1)&(z>-70)&(z<651),12);setm((spine<.67)&(z>-70)&(z<651),11)
    setm((spine<1)&(z>0)&(z<647)&(abs((z+13)%26-13)<2),56)
    cord=x*x+(y+72)**2
    setm((cord<100)&(z>24)&(z<656),24);setm((cord<36)&(z>24)&(z<656),94)
    rib=((np.hypot(x/147,y/88)-1)*93/6)**2+((np.mod(z-.09*y,26)-13)/6)**2
    setm((rib<1)&(z>213)&(z<529),12);setm((rib<.27)&(z>213)&(z<529),11)
    setm((rib<1)&(z>213)&(z<529)&(abs(x)<34)&(y>0),22)
    oval(12,0,86,395,14,7,90)
    for k,r in [(91,0),(24,7),(16,10),(17,22)]:oval(k,0,-8,777,84-r,89-r,98-r)
    for s in (-1,1):
        oval(44,s*34,73,754,13,13,13);oval(41,s*34,81,754,6,4,7)
    oval(103,0,58,683,29,28,12)
    return a
def axis(half,dx,k):
    n=int(np.ceil((half+60)/dx));x=np.arange(-n,n+1)*dx
    def stretch(q):return 1+1j*15/(60*k)*np.clip((abs(q)-half)/60,0,1)**2
    d=sparse.diags([-np.ones(2*n),np.ones(2*n)],[0,1],shape=(2*n,len(x)),format='csr')/dx
    return x,-d.T@sparse.diags(1/stretch(x[:-1]+dx/2))@d,sparse.diags(stretch(x))
def fields(row,f,dx,change=None,return_field=False,shift=0,shift_y=0):
    k=2*np.pi*f/299.792458;z=levels[row]
    half=535 if -130<z<580 else 245 if z<615 else 128
    X,Lx,Sx=axis(half,dx,k);Y,Ly,Sy=axis(202 if z<-740 else 151,dx,k)
    x,y=np.meshgrid(X,Y,indexing='ij')
    a=body(x,y,z) if not getattr(change,'blind',False) else None
    if change is not None:a=change(x,y,a)
    if np.iscomplexobj(a):
        mask=a.real>1.01
        q=a[mask]-1
    else:
        mask=a!=5
        q=table()[f][a[mask]]-1
    delta=np.zeros(a.shape,complex);delta[mask]=q
    L=sparse.kron(Lx,Sy)+sparse.kron(Sx,Ly)+k*k*(sparse.kron(Sx,Sy)+sparse.diags(delta.ravel()))
    p=np.c_[x[mask],y[mask]]
    g=.25j*hankel1(0,k*cdist(p,sites(row)-[shift,shift_y]))
    op=splu(L.tocsc(),permc_spec='MMD_AT_PLUS_A')
    U=g.copy()
    for i in range(0,64,4):
        rhs=np.zeros((a.size,4),complex);rhs[mask.ravel()]=-k*k*q[:,None]*g[:,i:i+4]
        v=op.solve(rhs)
        if i==0:assert np.linalg.norm(L@v-rhs)<1e-6*np.linalg.norm(rhs)
        U[:,i:i+4]+=v[mask.ravel()]
    S=(k*dx)**2*g.T@(q[:,None]*U)
    assert np.linalg.norm(S-S.T)<1e-5*np.linalg.norm(S)
    if return_field:return S,p,U,a[mask]
    return S
def task(args):
    row,f,dx=args
    start=time.time()
    path=work/f'wave_{row}_{f}_{dx}.npy'
    if not path.exists():np.save(path,fields(row,f,dx))
    print(row,f,dx,round(time.time()-start,2),flush=True)
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    table();np.savetxt(out/'sites.csv',nodes,delimiter=',',header='x_mm,y_mm,z_mm',comments='')
    with ProcessPoolExecutor(max_workers=2) as p:
        list(p.map(task,[(i,2.437,2.5) for i in [22]+[j for j in range(32) if j!=22]]))
