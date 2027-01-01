"""Offline receiver-pair phase prediction from two contiguous 40 us chirps."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.signal import resample_poly
from iqtx import encode, crc
from capture_c3_iqalign import decode_words
from plot_usb_iq import signal

N = 640
FS = 16e6
MM_PER_DEG = 299792458e3 / 2.437e9 / 720


def wrap(x):
    return (np.asarray(x)+180)%360-180


def estimate(x, template, start, baseline=1600):
    """Use only the first sweep for carrier fit. Second sweep is held out."""
    x = x - x[:baseline].mean()
    t = (np.arange(N)-(N-1)/2)/FS
    # Search around device timing without choosing the best of the two pilots.
    candidates = np.arange(start-240, start+241)
    if candidates.min()<0 or candidates.max()+2*N>len(x):
        raise ValueError('Timing outside capture')
    chunks = np.lib.stride_tricks.sliding_window_view(x,N)[candidates]
    bank = template * np.exp(2j*np.pi*np.arange(-150000,150001,5000)[:,None]*t)
    scores = abs(chunks @ bank.conj().T)
    i,j = np.unravel_index(scores.argmax(),scores.shape)
    k = int(candidates[i])
    first, second = x[k:k+N], x[k+N:k+2*N]
    coarse = j*5000-150000

    def phase_vector(hz):
        return template*np.exp(2j*np.pi*hz*t)

    fit = minimize_scalar(lambda f: -abs(np.vdot(phase_vector(f),first)),
                          bounds=(coarse-5000,coarse+5000), method='bounded')
    model = phase_vector(fit.x)
    a,b = (np.vdot(model,z)/(np.linalg.norm(model)*np.linalg.norm(z)+1e-20)
           for z in (first,second))
    return dict(lag_us=k/16, cfo_hz=float(fit.x), corr=[float(abs(a)),float(abs(b))],
                phase_deg=float(np.angle(a,deg=True)),
                residual_deg=float(wrap(np.angle(b*a.conjugate(),deg=True)-360*fit.x*N/FS)))


def record(path):
    meta = json.loads((path/'report.json').read_text())
    ref = json.loads((path/'reference.json').read_text())
    rate, words = encode(ref,meta['peak'])
    if (len(words)!=80*rate or words[:40*rate]!=words[40*rate:] or
            crc(words)!=meta['crc'] or meta['peak']!=24):
        raise ValueError('Expected two identical pilots at peak 24')
    tx = decode_words(np.array(words,dtype='<u4'))
    template = resample_poly(tx[:,0]-1j*tx[:,1],16,rate)[:N]
    active = meta['tx']!='disarmed'
    if active and not meta['tx'].startswith(f'DAC_DONE {rate} {80*rate} '):
        raise ValueError('Missing DAC acknowledgement')
    offset = int(meta['tx'].split('offset_us=')[1]) if active else {40:3450,80:6400}[rate]
    start = 16*(offset-1000*meta['rx_frame'])
    rx = [signal(path,k) for k in ('rx0','rx1')]
    a,b = [estimate(x,template,start) for x in rx]
    peak = float(max(max(abs(x.real).max(),abs(x.imag).max()) for x in rx))
    return dict(name=path.name,rate=rate,active=active,offset_us=offset if active else None,
                peak=peak,receivers=[a,b],
                accepted=bool(active and min(a['corr']+b['corr'])>=.5 and peak<511),
                pair_deg=float(wrap(a['phase_deg']-b['phase_deg'])),
                error_deg=float(wrap(a['residual_deg']-b['residual_deg'])))


def displacement(errors, test):
    """Inject motion into measured pair residuals, separately from fitting drift."""
    train = errors[~test]
    hold = errors[test]
    if not len(train) or not len(hold):
        return None
    gate = 3*np.sqrt(np.mean(train**2))
    steps = np.array([0,.25,.5,1,2,3,4,5,7.5,10])
    delta = np.deg2rad(steps[:,None,None]/MM_PER_DEG)*np.array([-1,1])[None,:,None]
    phase = np.arange(36)*2*np.pi/36
    echo = .25*np.exp(1j*phase)
    mixed = np.angle((1+echo*np.exp(1j*delta))/(1+echo))
    def hit(motion):
        return (100*np.mean(abs(wrap(hold+np.rad2deg(motion[...,None])))>gate,
                            axis=(1,2,3))).tolist()
    return dict(train=len(train),test=len(hold),gate_deg=float(gate),steps_mm=steps.tolist(),
                isolated_pct=hit(delta),quarter_echo_pct=hit(mixed))


def position_budget(pair_deg):
    """Ideal centered ring, one TX included. Pair variance is twice per-RX variance."""
    sigma = 2*MM_PER_DEG*np.sqrt(np.mean(np.square(pair_deg))/2)
    result = {}
    for units in (2,3,5,10,100):
        angles = np.arange(units-1)*2*np.pi/(units-1)
        g = np.column_stack((np.cos(angles),np.sin(angles)))
        g -= g.mean(axis=0)  # eliminate the unknown common TX term
        if np.linalg.matrix_rank(g,tol=1e-10)<2:
            result[units] = None
            continue
        rms = float(sigma*np.sqrt(np.trace(np.linalg.inv(g.T@g))))
        result[units] = dict(xy_rms_mm=rms,with_1mm_floor=float(np.hypot(rms,1)))
    return result


def summarize(rows,rate):
    all_rows = [r for r in rows if r['rate']==rate and r['active']]
    keep = [r for r in all_rows if r['accepted']]
    result = dict(rate=rate,total=len(all_rows),accepted=len(keep))
    if not keep:
        return result
    dt = [1000*(r['receivers'][0]['lag_us']-r['receivers'][1]['lag_us']) for r in keep]
    result['lag_difference_std_ns'] = float(np.std(dt))
    e = np.array([r['error_deg'] for r in keep])
    p = np.array([r['pair_deg'] for r in keep])
    result.update(median_deg=float(np.median(abs(e))),p90_deg=float(np.percentile(abs(e),90)),
                  median_corr=float(np.median([a['corr'] for r in keep for a in r['receivers']])),
                  median_abs_mm=float(np.median(abs(e))*MM_PER_DEG),
                  p90_abs_mm=float(np.percentile(abs(e),90)*MM_PER_DEG),
                  resultant=float(abs(np.exp(1j*np.deg2rad(p)).mean())))
    test = np.array([int(r['name'].split('-')[1])>=8 for r in keep])
    result['motion'] = displacement(e,test)
    if test.any() and (~test).any():
        # Exploratory constant pair bias. Center circularly before taking the median.
        anchor = np.angle(np.exp(1j*np.deg2rad(e[~test])).mean(),deg=True)
        bias = float(wrap(anchor+np.median(wrap(e[~test]-anchor))))
        corrected = wrap(e-bias)
        result['position'] = position_budget(corrected[test])
        result['calibration'] = dict(bias_deg=bias,
            rms_deg=float(np.sqrt(np.mean(corrected[test]**2))),
            before_deg=float(np.median(abs(e[test]))),
            after_deg=float(np.median(abs(corrected[test]))),
            after_p90_deg=float(np.percentile(abs(corrected[test]),90)),
            motion=displacement(corrected,test))
    if len(p)>1:
        result['across_deg'] = float(np.median(abs(wrap(np.diff(p)))))
    return result


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('paths',nargs='+',type=Path)
    args = p.parse_args()
    rows = [record(f.parent) for root in args.paths for f in sorted(root.glob('*/report.json'))]
    print(json.dumps(dict(summary=[summarize(rows,r) for r in (40,80)],records=rows),
                     indent=2,allow_nan=False))
