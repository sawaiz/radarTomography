"""Independent sub-GHz queue. Publish only complete aligned triplets."""
import sys,os,json,time,shutil
import numpy as np
from sweep import base,solve
from suite import order

out=base/'rust915'
out.mkdir(exist_ok=True)
solver=['wsl.exe','-e','/home/sawaiz/ringbench1229/ems'] if os.name=='nt' else [os.environ['EMS_BIN']]
sys.stdout=sys.stderr=open(out/'worker.log','a',buffering=1)
def status(done,stage):
    tmp=out/'progress.tmp'
    tmp.write_text(json.dumps(dict(done=done,total=96,stage=stage,updated=time.ctime())))
    tmp.replace(out/'progress.json')
sites=order()[:32]
spectra=[]
for j,tx in enumerate(sites):
    block=[]
    for i,state in enumerate(['empty','torso','insert']):
        status(j*3+i,f'{tx} {state}')
        if shutil.disk_usage(base).free<3*1024**3:raise RuntimeError('Disk space')
        solve(out,'sub',tx,'H',state=='empty',1280,insert=state=='insert',fixed=True,solver=solver)
        with np.load(out/f'sub_{tx}H_{state}'/'field.npz') as d:
            if not (j or i): n,f,t=[d[k] for k in ['nodes_mm','f_GHz','time_s']]
            for k,a in [('nodes_mm',n),('time_s',t),('f_GHz',f),('rx',np.delete(np.arange(256),tx))]:
                np.testing.assert_array_equal(d[k],a)
            assert t[-1]>18e-9 and np.isfinite(d['iq']).all()
            block.append(d['iq'])
    e,a,b=block
    spectra.append([e,a-e,b-a])
    np.savez_compressed(out/'partial.npz',data=np.swapaxes(spectra,0,1),nodes=n,freq=f,time_s=t,tx=sites[:j+1])
    (out/'partial.npz').replace(out/'matrix.npz')
status(96,'complete')
