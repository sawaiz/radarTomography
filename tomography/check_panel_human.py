from panel_human import *
import json
html=(out/'explore.html').read_text()
stats=json.loads(html.split(',stats=',1)[1].split(';',1)[0])
assert len(stats)==350
for n in (10,20):
    for z in (ranges if n==10 else [2]):
        for f in bands:
            with np.load(cache/f'{n}_{f}_{z}.npz') as m:
                iq=m['iq'];s=m['scene'];xy=m['xy']
                assert np.all(np.isfinite(iq)) and np.max(abs(iq.diagonal()))==0
                assert np.linalg.norm(s-s.T) < 1e-5*np.linalg.norm(s)
                power=m['power'][cases.index('combined')].ravel()
                for i in [0,len(grid)//2,30225]:
                    r=np.linalg.norm(grid[i]+[0,0,z]-xy,axis=1)
                    w=np.exp(2j*np.pi*r*f/.299792458)/r
                    check=abs(np.sum(iq*np.outer(w,w)))**2
                    np.testing.assert_allclose(check,power[i],rtol=.0005,atol=power.max()*1e-8)
                for case in cases:
                    key=f'{n}_{z}_{f}_{case}'
                    assert html.count('"'+key+'"')==2 and 0<=stats[key][1]<=1
print('Passed 35 IQ matrices, 105 independent pixel checks and 350 viewer entries.')
