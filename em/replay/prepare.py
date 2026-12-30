"""Run in the Chimera project root or use local cached archives."""
from pathlib import Path
import numpy as np
import sys
files=['sub915job/rust915/matrix.npz','night1230/fixed_1700_H32/matrix_H.npz']
if len(sys.argv)>1:files=[Path(sys.argv[1])/f for f in ('rust915.npz','matrix_H.npz')]
for name,path in zip(['lo','hi'],files):
    d=np.load(path)
    n,tx=d['nodes'],d['tx']
    rx=np.array([np.delete(np.arange(256),k) for k in tx])
    a=np.arctan2(n[:,1],n[:,0])
    c=np.cos(a[tx,None]-a[rx])
    e,s,i=d['data']
    assert e.shape==(32,13,255,2)
    ref=e+s
    scale=np.sqrt(np.mean(abs(ref)**2))
    with open(name+'.bin','wb') as f:
        for x in [d['freq'],rx,c]:x.astype('<f8').tofile(f)
        for x in [ref,i]:(x/scale).astype('<c16').tofile(f)
    print(name,scale)
