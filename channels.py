"""Pack or restore the complete P0 channel records using reciprocal symmetry."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
root=Path(__file__).parent/'results'
archive=root/'archive'
files={'609':'c3_32','800':'c3_32_800'}

def digest(a):
    return hashlib.sha256(a.tobytes(order='C')).hexdigest()

def compress(tag):
    with np.load(root/(files[tag]+'.npz')) as data:
        info={key:data[key] for key in ('positions_mm','axes','targets_mm','rx','tx','f_Hz','a_sqrtW')}
        rx,tx=info['rx'],info['tx']
        half=rx<tx
        order=np.argsort(tx*256+rx)
        delta=data['delta']
        np.testing.assert_array_equal(delta,delta[:,order])
        # Most entries of the direct field repeat exactly under array symmetries.
        s=data['S_empty']
        np.savez_compressed(archive/(tag+'_index.npz'),**info)
        hashes={key:digest(data[key]) for key in data.files}
        (archive/(tag+'.json')).write_text(json.dumps(hashes,indent=2)+'\n')
        for i,block in enumerate(np.array_split(np.arange(len(s)),3)):
            # Use bit patterns so that signed zeros are preserved.
            values,inverse=np.unique(np.ascontiguousarray(s[block]).view('V16'),return_inverse=True)
            np.savez_compressed(archive/f'{tag}_band{i}.npz',direct=values.view('complex128'),
                                index=inverse.astype(np.int32).reshape(len(block),-1),
                                delta=delta[block][:,half])

def restore(tag,write):
    with np.load(archive/(tag+'_index.npz')) as z:
        info=dict(z)
    rx,tx=info['rx'],info['tx']
    rev=np.argsort(tx*256+rx)
    half=rx<tx
    direct=[];scattered=[]
    for i in range(3):
        with np.load(archive/f'{tag}_band{i}.npz') as b:
            direct.append(b['direct'][b['index']])
            scattered.append(b['delta'])
    base=np.vstack(direct)
    delta=np.empty_like(base)
    delta[:,half]=np.vstack(scattered)
    delta[:,~half]=delta[:,rev[~half]]
    a=info['a_sqrtW']
    info.update(S_empty=base,delta=delta,S_loaded=base+delta,b_empty_sqrtW=a*base,b_loaded_sqrtW=a*(base+delta))
    expected=json.loads((archive/(tag+'.json')).read_text())
    for k,h in expected.items():
        if digest(info[k])!=h:raise ValueError(f'Checksum failed for {tag} {k}')
    print(f'{tag} geometry, {len(expected)} original arrays verified')
    if write:
        path=root/(files[tag]+'.npz')
        if not path.exists():np.savez_compressed(path,**info)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action',choices=['pack','check','restore'])
    args=ap.parse_args()
    for tag in files:
        if args.action=='pack':compress(tag)
        restore(tag,args.action=='restore')
