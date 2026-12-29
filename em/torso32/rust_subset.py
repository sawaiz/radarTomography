"""Re-solve eight azimuths at the ring midplane with Rust ems, both polarizations."""
import os, subprocess, time
from pathlib import Path
import numpy as np
from sweep import setup, H

def run(root):
    binary=Path(os.environ.get('EMS_BIN','build/rust_ems/target/release/ems')).resolve()
    for tx in (128,144,136,152,132,148,140,156):
        for pol in 'HV':
            ids=np.delete(np.arange(256),tx)
            for scene in ['empty','torso','insert']:
                path=root/f'{tx}{pol}_{scene}'
                path.mkdir(exist_ok=True,parents=True)
                if (path/'samples.npz').exists(): continue
                nodes,_=setup(path,'low',tx,pol,scene=='empty',800,scene=='insert',end_criteria=1e-12)
                start=time.monotonic()
                with (path/'log').open('w') as log:
                    subprocess.run([binary,'geometry.xml','--numThreads=4'],cwd=path,
                                   stdout=log,stderr=subprocess.STDOUT,check=True)
                elapsed=time.monotonic()-start
                d=np.array([np.loadtxt(path/f'e{i}',comments='%') for i in ids])
                assert np.all(d[:,:,0]==d[0,:,0]) and np.isfinite(d).all()
                field=np.stack([(d[:,:,1:]*H[ids,None]).sum(-1),d[:,:,3]],axis=-1)
                np.savez_compressed(path/'tmp.npz',field=field,time_s=d[0,:,0],elapsed=elapsed,nodes=nodes)
                (path/'tmp.npz').replace(path/'samples.npz')
                print(path,elapsed,flush=True)
if __name__=='__main__':
    run(Path('build/rust_subset'))
