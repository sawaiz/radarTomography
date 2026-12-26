"""One-tone dual-polarization sensitivity, all 63,488 off-board ordered pairs."""
import numpy as np
from quick import geometry,metrics,out
from ring import C,UP,dyadic
import csv

def fields(q,z):
    xyz,pol=geometry(32,800)
    g=dyadic(q[:,None,None]-xyz-z*UP,np.array([2*np.pi*2.442e9/C]))[0]
    return np.einsum('qnpij,naj->qnpai',g,pol).reshape(len(q),32,8,3)

def dot(a,b):
    # <A,B> for arrays of reciprocal vector scatter matrices E E^T.
    m=a.conj().swapaxes(-2,-1)@b
    return (m.sum(1)**2).sum((1,2))-(m**2).sum((1,2,3))

def run():
    u=np.arange(-160,161.)
    rows=[]
    for ax in [0,2]:
        for offset in [0,200,300,400]:
            q=u[:,None]*np.eye(3)[ax]+UP*offset
            g=np.zeros(len(u),complex)
            w=np.zeros(len(u))
            for z in [0]+[v for i in range(20,301,20) for v in [-i,i]]:
                a=fields(q,z)
                g+=dot(a,a[160:161])
                w+=dot(a,a).real
                if z in (0,300):
                    p=abs(g)**2/(w*w[160])
                    def width(y):
                        i=np.flatnonzero(y<.5)
                        if not len(i):return np.nan
                        j=i[0]
                        return j-1+(.5-y[j-1])/(y[j]-y[j-1])
                    if not ax and not offset and not z:
                        mask=np.repeat(np.arange(32),8)
                        b=a[160].reshape(256,3)
                        s=b@b.T
                        np.testing.assert_allclose(w[160],np.sum(abs(s[mask[:,None]!=mask])**2))
                    row=[1 if not z else 31,offset,'xz'[ax//2],round(width(p[160:])+width(p[160::-1]),2),10*np.log10(w[160])]
                    print(row)
                    rows.append(row)
    with (out/'vector.csv').open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['heights','target_z_mm','axis','width_mm','norm_squared_dB_arbitrary'])
        writer.writerows(rows)

if __name__=='__main__':run()
