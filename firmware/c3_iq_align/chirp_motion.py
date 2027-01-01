"""Model relative phase and a normal-reflection displacement using measured C3 backgrounds."""
import argparse
import json
from pathlib import Path
import numpy as np

RATE = 16
T = (np.arange(80*RATE)+.5)/RATE
CENTERS = np.arange(1,80,2)-40.
STEPS = np.array([0,.1,.25,.5,1,2,3,5,7.5,10])
MODES = ['Up / down','Coded quartet','Pilot bracket','Repeated chirps','Shared-path bracket']
RAD_MM = 4*np.pi*2412/299792.458


def waveform(mode,t):
    """10 MHz sweep, time in us. Return phasor and instantaneous MHz."""
    bracket = mode in (2,4)
    d = (40,20,20,10,20)[mode]
    j = np.floor(t/d).astype(int)
    u = t-j*d
    sign = np.where((j-int(bracket))%2,-1.,1.)
    phase = sign*np.pi*10*u*(u/d-1)
    freq = sign*10*(u/d-.5)
    if mode == 1:
        phase += np.pi*(j==3)
    if bracket:
        pilot = (t<20)|(t>=60)
        phase = np.where(pilot,2*np.pi*1.25*t,phase)
        freq = np.where(pilot,1.25,freq)
    return np.exp(1j*phase),freq


def blocks(y):
    return y.reshape(*y.shape[:-1],40,-1).mean(-1)


def channels(p,mode):
    """Linear matched projections. No knowledge of the simulated CFO in the estimator."""
    w,f = waveform(mode,T)
    n = len(p['gap'])
    epoch = np.stack([np.zeros(n),p['gap']],axis=1)[:,None,:,None]
    t = epoch + T
    skew = p['ppm'][:,None,None,None]*np.array([0,1])[None,:,None,None]*1e-6
    tx_time = T - t*skew
    osc = np.exp(2j*np.pi*p['cfo'][:,:,None,None]*t*1e-6)
    # A measured two-pilot prediction residual is a stress term, not pure LO noise.
    osc[:,1,1] *= np.exp(1j*np.deg2rad(p['innovation']))[:,None]
    w0 = waveform(mode,tx_time)[0]
    echo = waveform(mode,tx_time[:,1]-.003)[0]  # 3 ns excess path
    direct = blocks(w0*osc*w.conj())
    delayed = blocks(echo*osc[:,1]*w.conj())
    noise = blocks(p['noise']*w.conj()/p['rms'][:,:,None,None])
    return direct,delayed,noise,blocks(f)


def phase_change(mode,a,b,freq,gaps):
    """Receiver ratio phase per 2 us. Fit phase, time slope and frequency slope."""
    angles = np.unwrap(np.angle(b*a.conj()),axis=-1)
    if mode in (2,4):
        # Symmetric pilots on either side provide the interpolated phase at center.
        middle = abs(CENTERS)<20
        intercept = angles[...,middle].mean(-1)-angles[...,~middle].mean(-1)
        return intercept[...,1]-intercept[...,0]
    design = np.stack([np.ones(40),CENTERS,freq],axis=1)
    coef = angles @ np.linalg.pinv(design).T
    return coef[...,1,0]-coef[...,0,0]-coef[...,0,1]*gaps


def trial(p,mode,projection,ratio):
    direct,delayed,noise,f = projection
    # Eight static path phases per capture. Same nuisance samples at each displacement.
    phi = np.arange(8)*np.pi/4
    move = STEPS[:,None,None,None,None]*RAD_MM*np.array([0,1])[None,None,None,:,None]
    steering = np.exp(-1j*move*(1+f/2412))
    fixed = direct[:,1]
    if ratio:
        echo = ratio*np.exp(1j*phi[:,None,None,None])*delayed
        scene = fixed+echo*steering
    else:
        scene = fixed*steering
    if mode==2:
        scene = np.where(abs(CENTERS)<20,scene,fixed)
    a = direct[:,0]+noise[:,0]
    b = scene+noise[:,1]
    change = phase_change(mode,a,b,f,p['gap'])
    return np.angle(np.exp(1j*change))


def wifi_control(p,ratio):
    """Add the same geometric motion to real, stationary two-pilot errors."""
    move = np.exp(-1j*STEPS[:,None,None]*RAD_MM)
    if ratio:
        echo = ratio*np.exp(1j*np.arange(8)*np.pi/4)[None,:,None]
        move = (1 + echo*move)/(1 + echo)
    return np.angle(move*np.exp(1j*np.deg2rad(p['innovation'])))


def metrics(delta,repeat,strict=False):
    # Train once on stationary records. Do not select the threshold on the repeat.
    train = delta[0,:,~repeat]
    threshold = 3*np.sqrt(np.mean(train**2)) if strict else np.percentile(abs(train),95)
    test = delta[:,:,repeat]
    null = np.rad2deg(test[0].ravel())
    hit = (abs(test)>threshold).mean(axis=(1,2))
    above = np.flatnonzero(np.minimum.accumulate(hit[::-1])[::-1]>=.9)
    return dict(median_deg=round(float(np.median(abs(null))),3),
                rms_deg=round(float(np.sqrt(np.mean(null**2))),3),
                p90_deg=round(float(np.percentile(abs(null),90)),3),
                gate_deg=round(float(np.rad2deg(threshold)),3),
                hit_pct=np.round(hit*100,1).tolist(),
                mm90=float(STEPS[above[0]]) if len(above) else None)


def run(p):
    snr = 20*np.log10(p['rms']/p['noise'].std(axis=(2,3)))
    rows = []
    for mode,name in enumerate(MODES):
        projection = channels(p,mode)
        clean = channels(dict(p,innovation=np.zeros_like(p['innovation'])),mode)
        for ratio in [0,.25,.1]:
            delta = trial(p,mode,projection,ratio)
            base = trial(p,mode,clean,ratio)
            unstressed = dict(strict=metrics(base,p['repeat'],True),**metrics(base,p['repeat']))
            rows.append(dict(mode=mode,ratio=ratio,unstressed=unstressed,strict=metrics(delta,p['repeat'],True),
                             **metrics(delta,p['repeat'])))
    for ratio in [0,.25,.1]:
        delta = wifi_control(p,ratio)
        rows.append(dict(mode=len(MODES),ratio=ratio,strict=metrics(delta,p['repeat'],True),
                         **metrics(delta,p['repeat'])))
    def bounds(v):
        return np.round(np.percentile(v,[0,50,100]),3).tolist()
    return dict(modes=MODES+['Wi-Fi pair control'],mm=STEPS.tolist(),train=int(sum(~p['repeat'])),test=int(sum(p['repeat'])),
                abs_cfo_hz=bounds(abs(p['cfo'])),abs_skew_ppm=bounds(abs(p['ppm'])),
                snr_db=bounds(snr),spacing_us=bounds(p['gap']),rows=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profiles',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    with np.load(args.profiles) as data:
        report = run(dict(data))
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
