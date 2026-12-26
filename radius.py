"""Vector one-tone resolution along orthogonal cuts through off-axis points."""
import csv
import numpy as np
from ring import Z
from vector import fields,dot,out

def half(p):
    ix=np.flatnonzero(p<.5)
    if not len(ix):return float('nan')
    j=ix[0]
    return j-1+(.5-p[j-1])/(p[j]-p[j-1])

with (out/'radial.csv').open('w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['radial_mm','z_mm','axis','FWHM_mm','max_outside_60mm_dB'])
    for radius,z0 in [(0,0),(100,0),(200,0),(300,0),(200,200)]:
        for i in range(3):
            u=np.arange(-90,91.)
            q=np.array([radius,0,z0])+np.eye(3)[i]*u[:,None]
            norm=0.
            g=0j
            for z in Z:
                a=fields(q,z)
                norm+=dot(a,a).real
                g+=dot(a,a[90:91])
            p=abs(g)**2/(norm*norm[90])
            row=[radius,z0,'xyz'[i],round(half(p[90:])+half(p[90::-1]),2),round(10*np.log10(p[abs(u)>=60].max()),2)]
            print(row,flush=True)
            w.writerow(row)
