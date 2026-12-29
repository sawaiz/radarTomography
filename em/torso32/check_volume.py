"""Check reconstructed air fields against openEMS repeat sections, never used for fitting."""
import csv
import h5py
import numpy as np
from scipy.interpolate import RegularGridInterpolator
from reconstruct_field import out, nodes, snap, f
from field_sections import CASES, work

def sections():
    d=np.load(out/'volume.npz')
    x,y,z=[d[k] for k in 'xyz']
    assert d['fields'].shape==(4,69,69,39,3)
    for i,(tx,pol,empty) in enumerate(CASES):
        for plane in ('axial','vertical'):
            filename=work/f'{tx}{pol}_{int(empty)}'/(plane+'.h5')
            with h5py.File(filename) as h:
                fd=h['FieldData/FD/f0']
                assert fd.attrs['frequency']==2437e6
                axes=[h['Mesh/'+k][:]*1000 for k in 'xyz']
                # DFT of a real transient vs openEMS positive-frequency phasor.
                field=fd[:].transpose(1,2,3,0)/2
            pts=np.stack(np.meshgrid(x,y,z,indexing='ij'),axis=-1)
            dim=next(j for j,a in enumerate(axes) if len(a)==1)
            select=[slice(None)]*3
            select[dim]=len([x,y,z][dim])//2
            q=pts[tuple(select)]
            known=RegularGridInterpolator(axes,field)(q)
            fitted=d['fields'][i][tuple(select)]
            mask=np.isfinite(fitted).all(-1)
            assert np.isfinite(known).all() and mask.sum()>1000
            yield i,plane,known,fitted,mask

def score():
    with (out/'sections.csv').open('w',newline='') as fh:
        w=csv.writer(fh,lineterminator='\n')
        w.writerow(['case','plane','samples','magnitude_correlation','median_abs_db','complex_nrmse'])
        for i,plane,r,p,m in sections():
            a,b=[np.linalg.norm(v[m],axis=-1) for v in (r,p)]
            row=[i,plane,m.sum(),np.corrcoef(a,b)[0,1],np.median(np.abs(20*np.log10(b/a))),np.linalg.norm(p[m]-r[m])/np.linalg.norm(r[m])]
            print(i,plane,m.sum(),np.round(row[3:],3),'ratio',np.vdot(p[m],r[m])/np.vdot(p[m],p[m]))
            w.writerow(row)
if __name__=='__main__':score()
