"""Fixed-duration TX128H comparison. Check late-arrival sensitivity on a single column."""
import json,os,subprocess
from pathlib import Path
import numpy as np
from sweep import H,setup
from ring_image import OUT

def traces(solver,state):
    place=Path('build/window_check')/solver/state
    place.mkdir(parents=True,exist_ok=True)
    if not (place/'samples.npz').is_file():
        setup(place,'low',128,'H',state=='empty',1700,state=='insert',end_criteria=1e-15)
        env=os.environ.copy()
        if solver=='ems':
            binary=str(Path(os.environ.get('EMS_BIN','build/rust_ems/target/release/ems')).resolve())
        else:
            binary='openEMS'
            if Path('build/a16lib').exists():
                env['DYLD_LIBRARY_PATH']=str(Path('build/a16lib').resolve())
        with (place/'log').open('w') as log:
            subprocess.run([binary,'geometry.xml','--numThreads=4'],cwd=place,stdout=log,stderr=subprocess.STDOUT,env=env,check=True)
        ids=np.delete(np.arange(256),128)
        d=np.array([np.loadtxt(place/f'e{i}',comments='%') for i in ids])
        assert np.all(d[:,:,0]==d[0,:,0]) and np.isfinite(d).all()
        field=np.stack([(d[:,:,1:]*H[ids,None]).sum(-1),d[:,:,3]],axis=-1)
        np.savez_compressed(place/'samples.npz',field=field,t=d[0,:,0])
    with np.load(place/'samples.npz') as d:
        return d['field'],d['t']


def main():
    waves=[traces(k,s) for k in ('openEMS','ems') for s in ('empty','torso','insert')]
    t=min((times for _,times in waves),key=len)
    for _,times in waves:
        np.testing.assert_allclose(t,times[:len(t)],atol=1e-18,rtol=1e-7)
    norm=np.linalg.norm
    results=[]
    for n in sorted(set([140,152,180,200,225,260,300,350,400,len(t)])):
        if n>len(t):continue
        e,b,i,u,v,w=[np.einsum('t,rtp->rp',np.exp(-2j*np.pi*2.437e9*t[:n]),field[:,:n]) for field,_ in waves]
        gain=np.vdot(u,e)/np.vdot(u,u)
        results.append(dict(samples=n,end_ns=float(t[n-1]*1e9),
            openEMS_dB=float(20*np.log10(norm(i-b)/norm(b-e))),
            ems_dB=float(20*np.log10(norm(w-v)/norm(v-u))),
            change_error=float(norm((i-b)-gain*(w-v))/norm(i-b)),
            scatter_error=float(norm((b-e)-gain*(v-u))/norm(b-e))))
    OUT.mkdir(exist_ok=True,parents=True)
    (OUT/'time_window.json').write_text(json.dumps(results,indent=2)+'\n')
    print(results[-1])
if __name__=='__main__':
    main()
