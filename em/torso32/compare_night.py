"""Compare identical HH links across the original and fixed-duration torso runs."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
import density
from ring_image import migrate, metrics, grid

OUT=Path('results/tomography/night1230')


def compare(old, new):
    tx=new['tx']
    assert str(new['tx_pol'])=='H' and list(new['rx_pol'])==['H','V']
    assert len(set(tx))==32 and len(old['time_s'])==140 and len(new['time_s'])==425
    np.testing.assert_array_equal(new['nodes'],old['nodes'])
    np.testing.assert_array_equal(new['freq'],old['freq'])
    np.testing.assert_allclose(new['time_s'][:140],old['time_s'],rtol=1e-7,atol=1e-18)
    index=[list(old['tx']).index(k)*2 for k in tx]
    baseline=old['data'][:,index]
    summary={}
    insert=[]
    for label,values in [('short',baseline),('long',new['data'])]:
        assert values.shape==(3,32,13,255,2) and np.isfinite(values).all()
        # The common solver expects interleaved H/V transmit rows. Only H is selected.
        data=np.zeros((3,64,13,255,2),dtype=complex)
        data[:,::2,:,:,:1]=values[:,:,:,:,:1]
        folder=OUT/label
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'hh.npz'
            np.savez(path,tx=tx,freq=new['freq'],nodes=new['nodes'],data=data)
            density.run(path,'H',output=folder)
        insert.append(data[2])
        report=json.loads((folder/'density.json').read_text())
        summary[label]={k:20/np.log(10)*v['holdout_rmse'] for k,v in report['fits'].items()}
    fields=migrate(insert,tx,new['nodes'],new['freq'],0)
    np.savez_compressed(OUT/'insert.npz',grid=grid,images=fields)
    for name,field in zip(('short','long'),fields):
        peak=metrics(field)['peak_mm']
        summary[name].update(peak_mm=peak,miss_mm=float(np.linalg.norm(np.array(peak)-[79,12,0])))
    with np.load(OUT/'short/density.npz') as a,np.load(OUT/'long/density.npz') as b:
        summary['correlations']={k:float(np.corrcoef(a[k].ravel(),b[k].ravel())[0,1])
                                 for k in ('transmission','reflection','interference','in_plane','cross_only')}
    (OUT/'comparison.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
    print(summary)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('previous')
    p.add_argument('extended')
    args=p.parse_args()
    with np.load(args.previous) as old,np.load(args.extended) as new:
        compare(old,new)
