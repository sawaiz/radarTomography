"""Recompute the saved metrics and check dimensions and reciprocal pairs."""
import csv
import numpy as np
from .a16_arm_inverse import out,valid,score,roi,xyz,phantom
from .a16_arm import nodes,rows,freqs
from .a16_arm_cal import correct

raw=np.load(out/'rf.npz')
assert np.allclose(raw['nodes_mm'],nodes) and np.allclose(raw['f_GHz'],freqs)
assert np.allclose(np.diff(nodes[::16,2]),55.773,atol=.003)
assert np.allclose(np.linalg.norm(nodes[:,:2],axis=1),181.42,atol=.02)
assert valid.sum()==65024
for k in ['empty','control','lossy','clean_control','clean_lossy','noise','bone_delta']:
    v=raw[k]
    assert v.shape==(12,256,256) and np.isfinite(v).all() and not np.any(v[:,~valid])
    if k in ['empty','clean_lossy','clean_control']:
        assert np.allclose(v,v.transpose(0,2,1),rtol=1e-4,atol=1e-8)
assert np.isfinite(np.load(out/'shadow_rf.npz')['loaded']).all()
assert np.max(abs(correct(raw['empty'],raw['empty'],valid)))<1e-6
labels=phantom(xyz.reshape(-1,3)).reshape(roi.shape)
n=0
for table,archive in [('scores','volumes'),('calibration','calibrated'),('shadow','shadow')]:
    vols=np.load(out/(archive+'.npz'))
    for rec in csv.DictReader(open(out/(table+'.csv'))):
        k='_'.join(rec[j] for j in ('case','band','channel','rows'))
        v=vols[k]
        assert v.shape==roi.shape and np.isfinite(v).all() and not np.any(v[~roi])
        assert np.allclose(score(v,labels),[float(rec[j]) for j in ('r','outline_auc','inside_r','bone_dip')])
        n+=1
assert n==108
print(n,'volumes checked, 780288 simulated complex readings per full scan')
