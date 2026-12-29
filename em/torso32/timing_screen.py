"""Optimistic single-echo localization screen. No anatomy, FDTD or resolvability claims."""
import json
import numpy as np


def main():
    rng=np.random.default_rng(2437)
    a=np.arange(16)*2*np.pi/16
    ring=.4*np.column_stack((np.cos(a),np.sin(a)))
    # Sample 48 directed channels on an 800 mm ring.
    tx=np.repeat(np.arange(16),3)
    rx=(tx+np.tile([2,5,8],16))%16
    f=np.linspace(2.4e9,2.48e9,13)
    grid=np.mgrid[-.12:.121:.002,-.12:.121:.002].reshape(2,-1).T
    def forward(xy):
        r=np.linalg.norm(xy[:,None,:]-ring,axis=-1)
        return 1/(r[:,tx]*r[:,rx]), (r[:,tx]+r[:,rx])/299792458.
    amp,tau=forward(grid)
    targets=rng.uniform(-.1,.1,(80,2))
    at,tt=forward(targets)
    tone=2*np.pi*f[6]
    # Same noise draws across methods. Each link observes an isolated return.
    amplitude=np.log(at)+rng.normal(0,.12,tt.shape)
    phase=-2*np.pi*tt[:,:,None]*f+rng.normal(0,.18,tt.shape+(len(f),))
    phase+=rng.normal(0,.35,tt.shape+(1,))
    delta=np.unwrap(phase,axis=2)
    slope=-(delta@(f-f.mean()))/(2*np.pi*np.sum((f-f.mean())**2))
    slope_sd=.18/(2*np.pi*np.linalg.norm(f-f.mean()))
    def loss(a,b):
        return (np.sum(a*a,axis=1)[:,None]+np.sum(b*b,axis=1)-2*a@b.T)
    la=loss(amplitude,np.log(amp))/.12**2
    lp=(loss(np.cos(phase[:,:,6]),np.cos(-tone*tau))+
        loss(np.sin(phase[:,:,6]),np.sin(-tone*tau)))/(.35**2+.18**2)
    lg=loss(slope,tau)/slope_sd**2
    dt=rng.normal(size=tt.shape)
    def errors(obj):
        mm=1000*np.linalg.norm(grid[np.argmin(obj,axis=1)]-targets,axis=1)
        return np.percentile(mm,[50,90]).round(2).tolist()
    result={}
    for ps in [10,25,50,100,250,500,1000]:
        lt=loss(tt+dt*ps*1e-12,tau)/(ps*1e-12)**2
        result[ps]={name:errors(obj) for name,obj in zip(
            ['amplitude','phase','time','amp_phase','amp_phase_time','all_with_slope'],
            [la,lp,lt,la+lp,la+lp+lt,la+lp+lt+lg])}
    print(json.dumps(dict(note='Median and p90 localization error in mm. Ideal isolated echo, known phase and amplitude scale, independent timing, 2 mm grid.',trials=len(tt),by_timing_sd_ps=result),indent=2))


if __name__=='__main__':
    main()
