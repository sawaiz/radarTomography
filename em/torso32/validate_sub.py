"""Final single-site openEMS check of the Rust differential signal."""
import numpy as np
from pathlib import Path
import os,json
from sweep import solve,base
os.environ['PATH']=r'C:\opt\openEMS'+os.pathsep+os.environ['PATH']
root=base/'validation915'
states=['empty','torso','insert']
for state in states:
    solve(root,'sub',128,'H',state=='empty',1280,insert=state=='insert',fixed=True)
folders=[root,base/'rust915']
def path(folder,state):return folder/f'sub_128H_{state}'
for state in states:
    assert len({(path(folder,state)/'geometry.xml').read_bytes() for folder in folders})==1
data=[[dict(np.load(path(folder,state)/'field.npz')) for state in states] for folder in folders]
ref=data[0][0]
end=min(d['time_s'][-1] for group in data for d in group)
t=ref['time_s'][ref['time_s']<=end]
basis=np.exp(-2j*np.pi*1e9*np.outer(ref['f_GHz'],t))*np.diff(t).mean()
def integrate(d):
    for k in ['nodes_mm','rx','f_GHz']:
        np.testing.assert_array_equal(ref[k],d[k])
    a=d['field'].transpose(0,2,1).reshape(510,-1)
    w=np.array([np.interp(t,d['time_s'],r) for r in a])
    return (basis@w.T).reshape(13,255,2)
def spectra(group):
    e,b,i=map(integrate,group)
    return np.stack([e,b-e,i-b])
a,b=map(spectra,data)
gain=np.vdot(b[0],a[0])/np.vdot(b[0],b[0])
norm=np.linalg.norm
result=dict(tx=128,ns=t[-1]*1e9,samples=len(t),gain=[gain.real,gain.imag],
    empty_scatter_change_errors=[norm(x-y)/norm(x) for x,y in zip(a,gain*b)],
    openEMS_rust_change_db=[20*np.log10(norm(s[2])/norm(s[1])) for s in (a,b)])
print(result)
(root/'check.json').write_text(json.dumps(result,indent=2)+'\n')
