"""Refine the best openEMS tile and solve all eight board excitations on Chimera."""
from pathlib import Path
import numpy as np
from optimize import root,score,initial,pool
import json,time,sys,zipfile

def name(d,r):
    return f'd{d:g}_r{r:g}'

def check(p):
    cfg=json.loads((p/'setup.json').read_text())
    stats=(p/'openEMS_stats.txt').read_text().splitlines()
    steps=int(stats[2].split()[0])
    if steps>=cfg['steps']: raise RuntimeError(f'{p} hit time limit')
    return cfg

def rank(jobs):
    candidates=[]
    ref=None
    for key,_ in jobs:
        path=root/key
        cfg=check(path)
        with np.load(path/'column.npz') as data:
            if ref is None:ref=[data[k] for k in ('x_mm','y_mm','z_mm','f_Hz')]
            for k,expected in zip(('x_mm','y_mm','z_mm','f_Hz'),ref):
                np.testing.assert_array_equal(data[k],expected)
        metrics=score(path)
        candidates.append((metrics[5],metrics[6],float(cfg['diameter']),float(cfg['feed'])))
    return sorted(candidates)

def refine(screen):
    _,_,d,r=rank(screen)[0]
    jobs=[]
    for dx,feed in [(-.2,r),(.2,r),(0,7.2),(.2,7.2)]:
        diam=round(d+dx,2)
        jobs.append((name(diam,feed),dict(raster=.6,div=9,diameter=diam,feed=feed)))
    return jobs

def qualify(screen,extra):
    ranked=rank(screen+extra)
    print('Screen ranking (worst dB, mean power dB, diameter, feed)',ranked,flush=True)
    # Test the best two shapes on a separate shared 0.45 mm mesh.
    # All feed choices lie on this lattice.
    top=ranked[:2]
    verify=[('verify%d'%i,dict(raster=.45,div=12,diameter=d,feed=r)) for i,(_,_,d,r) in enumerate(top)]
    verify.append(('verifyP0',dict(raster=.45,div=12,diameter=32,feed=5.4)))
    pool(verify)
    fine=rank(verify)
    robust=[]
    for worst,avg,d,r in top+[(score(root/'d32_r5.4')[5],score(root/'d32_r5.4')[6],32.,5.4)]:
        fw,fa,_,_=next(t for t in fine if t[2:]==(d,r))
        robust.append((max(worst,fw),(avg+fa)/2,d,r))
    robust.sort()
    _,_,d,r=robust[0]
    print('Worst across grids',robust,flush=True)
    chosen=dict(diameter=d,feed=r,screen=ranked,validation=fine,robust=robust)
    (root/'selection.json').write_text(json.dumps(chosen,indent=2))
    board=[('port%d'%i,dict(scene='board',raster=.6,div=9,diameter=d,feed=r,tx=i)) for i in range(1,9)]
    pool(board)
    cols=[]
    for i,(job,_) in enumerate(board,1):
        p=root/job
        cfg=check(p)
        with np.load(p/'column.npz') as c:
            assert int(c['tx'])==i and cfg['diameter']==d and cfg['feed']==r
            if i==1:axes={k:c[k] for k in ('f_Hz','x_mm','y_mm','z_mm')}
            for key,expected in axes.items(): np.testing.assert_array_equal(c[key],expected)
            cols.append(c['S_rx'])
    s=np.stack(cols,axis=2)
    np.savez_compressed(root/'network.npz',S=s,**axes)
    print('All columns complete',s.shape,flush=True)
    with zipfile.ZipFile('qualification.zip','w',zipfile.ZIP_DEFLATED) as z:
        for path in root.rglob('*'):
            if path.is_file() and not any('partial_' in part for part in path.parts):z.write(path)

if __name__=='__main__':
    jobs=initial()
    if '--wait' in sys.argv:
        while not all((root/key/'column.npz').exists() for key,_ in jobs):time.sleep(20)
    else:pool(jobs)
    screen=jobs[7:]
    extra=refine(screen)
    pool(extra)
    qualify(screen,extra)
