from wifi_human import *
from scipy.spatial.distance import pdist
from wifi_layouts import span
def verify():
    rng=np.random.default_rng(29983)
    theta=rng.uniform(0,2*np.pi,10000)
    radius=np.r_[rng.uniform(1.12,6,3750),rng.uniform(6,19,6250)]
    u=np.c_[np.cos(theta),np.sin(theta)]*radius[:,None]/span
    with (out/'point_check.csv').open('w') as file:
        w=csv.writer(file);w.writerow(['layout','min_spacing_mm','peak_dB','p99_dB','objective'])
        for n in layouts:
            xy=np.loadtxt(out/(n+'.csv'),skiprows=1,delimiter=',')
            assert len(xy)==100 and np.allclose(np.ptp(xy[:,:2],axis=0),span)
            v=np.exp(2j*np.pi*xy[:,:2]@u.T)
            p=abs((v.sum(0)**2-(v*v).sum(0))/9900)**2
            row=[n,1000*pdist(xy).min(),m.db(p.max()),m.db(np.percentile(p,99)),np.mean(p**2)**.5+.1*p.max()]
            print(*row);w.writerow(row)
    if not (out/'summary.csv').exists():return
    rows=list(csv.DictReader((out/'summary.csv').open()))
    assert len(rows)==len(alllayouts)*len(m.ranges)*(len(ch)+len(cases))
    assert all(0<=float(r['AUC'])<=1 for r in rows)
    for z in m.ranges:
        for f,k in zip([2.437,5.18,24],['ch6','ch36','24GHz']):
            old=m.cache/f'10_{f}_{z}.npz'
            if old.exists():
                initial=np.load(old)['power'][m.cases.index('combined')]
                p=np.load(cache/f'regular_{z}.npz')[k]
                smooth=gaussian_filter(initial,.02/m.step)
                assert np.linalg.norm(p-smooth)/np.linalg.norm(smooth)<.0001
    print('Summary and previous images checked.')
if __name__=='__main__':verify()
