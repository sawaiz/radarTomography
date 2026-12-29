"""Paired causal controls and sensitivity maps. Never use the true field for the blind image."""
from ring32_inverse import *
checks=[(22,'lungs'),(22,'heart'),(22,'spine'),(18,'liver'),(18,'kidneys'),(29,'white_matter'),(9,'femurs')]
def removed(x,y,a,key):
    a=a.copy()
    if key=='heart':a[(a==52)|((a==7)&(y>5))]=47
    if key=='lungs':a[a==66]=47
    if key=='liver':a[a==63]=47
    if key=='kidneys':a[a==57]=47
    if key=='spine':a[np.isin(a,[12,11,94,24,56])&(abs(x)<32)&(y<-30)]=47
    if key=='white_matter':a[a==17]=16
    if key=='femurs':a[np.isin(a,[12,14])]=74
    return a
def run(job):
    row,name,f,dx=job
    def change(x,y,a):return removed(x,y,a,name)
    s=np.load(work/f'wave_{row}_{f}_{dx}.npy')
    alt,p,u,a=fields(row,f,dx,change,True)
    np.save(work/f'null_{name}_{f}.npy',alt)
    delta=s-alt
    iq,g=acquire(s,row,f);repeat,_=acquire(s,row,f,1)
    iq0,_=acquire(alt,row,f,1)
    # Optimistic diagnostic: reference-specific background fields from organ-removed simulation
    k=2*np.pi*f/299.792458
    a0=body(p[:,0],p[:,1],levels[row])
    roi=a0!=a
    rows=[]
    for mode,m in zip(['opposite','local','all'],masks(row)):
        rms=lambda x:np.linalg.norm(x[m])
        db=lambda v:20*np.log10(max(1e-20,v))
        rows.append([row,name,f,mode,db(rms(delta)/rms(s)),db(rms(delta)/rms(iq-repeat)),roi.sum()*dx**2])
    print(name,f,'change vs repeat dB',round(rows[2][4],2),flush=True)
    if f==2.437:
        def adj(r):
            y=((r*masks(row)[2])@u.conj().T).T
            return abs((y*u.conj()).sum(1))/np.maximum(np.sum(abs(u)**2,1),1e-20)
        np.savez_compressed(work/f'diagnostic_{name}.npz',p=p,mask=roi,clean=adj(delta),noisy=adj(iq-iq0),repeat=adj(iq-repeat))
    return rows
if __name__=='__main__':
    with (out/'removal.csv').open('w') as file:
        w=csv.writer(file);w.writerow(['ring_zero_based','replacement','GHz','sector','signal_change_dB','change_vs_repeat_dB','changed_mm2'])
        for f,dx in [(2.437,2.5),(5.18,1.5)]:
            for row,name in checks:w.writerows(run((row,name,f,dx)));file.flush()
