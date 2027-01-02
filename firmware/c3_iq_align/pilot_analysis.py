"""Offline, fixed-role 6 MHz pilot + two 40 us chirps, 80 TX / 16 RX."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly
from scipy.optimize import minimize_scalar
from iqtx import encode, crc
from capture_c3_iqalign import decode_words
from plot_usb_iq import signal
from usb_phase import wrap, estimate, position_budget, displacement, N, FS
from usb_chirp import reference


def firmware_check(x,report):
    weights = np.round(256*np.exp(-2j*np.pi*3*np.arange(64)/8))
    bins = x[:len(x)//64*64].reshape(-1,64) @ weights
    if 'track_mdeg' in report:
        j = report['first']
        if not 0<=j<=len(bins)-18:
            raise ValueError('Missing tracker window')
        b = bins[j:j+18]
        z = np.trunc(b.real/2048)+1j*np.trunc(b.imag/2048)
        coarse = x.reshape(-1,64)[j:j+18,::4]
        h = np.sum(coarse[:,::2]-coarse[:,1::2],axis=1)
        power = int(np.sum(np.floor(np.abs(h)**2/256+1e-8))//18)
        energy = np.vdot(z,z).real
        adjacent = np.vdot(z[:-1],z[1:]).real
        lock = power>=60 and energy>=18*64*50 and adjacent>energy-energy//4
        if power!=report['power'] or lock!=report['locked']:
            raise ValueError('Tracker decision disagrees with IQ')
        if not lock:
            return None
        err = wrap(np.angle(z,deg=True)-np.array(report['track_mdeg'])/1000)
        if max(abs(err))>.06:
            raise ValueError('Tracker phase disagrees with IQ')
        return float(max(abs(err)))
    power = np.convolve(abs(bins)**2,np.ones(18),'valid')
    j = int(power.argmax())
    if j!=report['first']:
        raise ValueError('Pilot window mismatch')
    degrees = np.angle(bins[[j+4,j+14]],deg=True)
    return float(max(abs(wrap(degrees-np.array(report['phase_mdeg'])/1000))))


def curvature(h):
    # 1 MHz separation. Common phase and linear phase both cancel.
    return h[80:]*h[:-80]*h[40:-40].conj()**2


def channel(x,template,model,start,report):
    if start<=240:
        raise ValueError('Insufficient signal-free prefix')
    fit = estimate(x,template,start,baseline=min(1600,start-240))
    k = round(fit['lag_us']*16)
    t = np.arange(2*N)/FS
    y = (x[k:k+2*N]-x[:min(400,k)].mean())*np.exp(-2j*np.pi*fit['cfo_hz']*t)
    y = y.reshape(2,N)
    pilot = np.exp(2j*np.pi*6e6*t[:N])
    # Joint projection removes finite-record leakage between the two bases.
    coeff = np.linalg.lstsq(np.column_stack([model,pilot,np.ones(N)]),y.T,rcond=None)[0]
    ratio = coeff[0]*coeff[1].conj()
    fit.update(common_deg=float(np.angle(ratio[0],deg=True)),
               step_deg=float(np.angle(ratio[1]*ratio[0].conj(),deg=True)),
               check_deg=firmware_check(x,report))
    bins = np.arange(-176,177)
    ref = np.fft.fft(template)[bins]
    rx = np.fft.fft(y[0])[bins]
    # Fit sub-sample timing on chirp bins only, without using the pilot phase.
    cross = rx*ref.conj()
    cross[abs(bins)<12] = 0
    delay = minimize_scalar(lambda d: -abs(np.sum(cross*np.exp(2j*np.pi*bins*d/N))),
                            bounds=(-1.5,1.5),method='bounded').x
    fit['delay_samples'] = float(delay)
    fit['aligned_deg'] = float(wrap(fit['common_deg']-360*6/16*delay))
    # Regularized channel, excluding DC neighbourhood and spectral nulls.
    h = rx*ref.conj()/(abs(ref)**2+.02*np.mean(abs(ref)**2))
    h[(abs(bins)<12)|(abs(ref)<.35*np.median(abs(ref)))] = 0
    return fit,curvature(h)


def read(path):
    meta = json.loads((path/'report.json').read_text())
    data = json.loads((path/'reference.json').read_text())
    rate,words = encode(data,meta['peak'])
    if (rate!=80 or len(words)!=6400 or crc(words)!=meta['crc'] or data['pilot_mhz']!=6
            or meta['rate_msps']!=16 or meta['gain']!=44 or meta['peak']!=24):
        raise ValueError('Unexpected waveform or receiver')
    active = meta['tx']!='disarmed'
    if active and not meta['tx'].startswith('DAC_DONE 80 6400 '):
        raise ValueError('Missing DAC status')
    reports = [meta[key] for key in ('rx0','rx1')]
    row = dict(name=path.name,mode=meta.get('pilot','batch'),compute_us=[r['compute_us'] for r in reports],
               pilot_power=[r['power'] for r in reports],active=active,
               device_phase_deg=[(np.array(r['phase_mdeg'])/1000).tolist() for r in reports])
    if 'batch' in meta:
        row.update(batch=meta['batch'],index=meta['index'])
    else:
        row.update(upload_ms=1000*meta['upload_s'],read_ms=1000*meta['read_s'])
    if meta.get('track') and not all(r['locked'] for r in reports):
        row.update(accepted=False,reason='missing pilot lock')
        return row,None
    if row['mode']=='compact':
        return row,None
    offset = int(meta['tx'].split('offset_us=')[1]) if active else 6060
    start = 16*(offset-6000)
    tx = decode_words(np.array(words,dtype='<u4'))
    template = resample_poly(tx[:,0]-1j*tx[:,1],1,5)[:N]
    i,q = np.array(reference(rate=80,pair=True)['iq']).T
    model = resample_poly(i+1j*q,1,5)[:N]
    xs = [signal(path,key,samples=2048 if 'batch' in meta else 16380) for key in ('rx0','rx1')]
    fits = []
    for x,r in zip(xs,reports):
        crop = r.get('crop',0)
        if crop%64 or not 0<=crop<=16380-len(x):
            raise ValueError('Invalid sample offset')
        # Batch windows retain six 4 us blocks before the detected pilot.
        center = 384 if 'batch' in meta else start
        fit,h = channel(x,template,model,center,dict(r,first=r['first']-crop//64))
        fit['lag_us'] += crop/16
        fits.append((fit,h))
    (a,ha),(b,hb) = fits
    peak = float(max(np.max(abs(x.view(float))) for x in xs))
    good = active and peak<511 and min(a['corr']+b['corr'])>=.5
    row.update(sense=a,reference=b,peak=peak,accepted=good,offset_us=offset,
               aligned_deg=float(wrap(a['aligned_deg']-b['aligned_deg'])),
               pair_hz=a['cfo_hz']-b['cfo_hz'],
               pair_deg=float(wrap(a['phase_deg']-b['phase_deg'])),
               error_deg=float(wrap(a['residual_deg']-b['residual_deg'])),
               step_deg=float(wrap(a['step_deg']-b['step_deg'])),
               ratio_deg=float(wrap(a['common_deg']-b['common_deg'])))
    return row,ha*hb.conj()


def stats(values):
    e = np.array(values)
    bias = float(np.median(e[:8]))
    c = wrap(e-bias)
    test = np.arange(len(c))>=8
    return dict(bias_deg=bias,median_deg=float(np.median(abs(e[test]))),
                corrected_deg=float(np.median(abs(c[test]))),
                rms_deg=float(np.sqrt(np.mean(c[test]**2))),
                p90_deg=float(np.percentile(abs(c[test]),90)))


def analyze(root):
    rows = []
    previous = None
    ids = None
    for p in sorted(root.glob('*/report.json')):
        meta = json.loads(p.read_text())
        if ids and ids!=meta['ids']:
            raise ValueError('Roles changed')
        ids = meta['ids']
        row,h = read(p.parent)
        if previous is not None and row.get('accepted') and rows[-1].get('accepted'):
            last = rows[-1]
            for key in ('pair_deg','ratio_deg','aligned_deg'):
                row['change_'+key] = float(wrap(row[key]-last[key]))
            z = h*previous.conj()
            row['spectral_change_deg'] = float(np.median(abs(np.angle(z[z!=0],deg=True))))
            host = meta['host_time']-prev_time
            diff = (meta['target']-prev_frame)%2048
            frames = diff+2048*round((host*1000-diff)/2048)
            if frames<=0 or abs(host*1000-frames)>100:
                raise ValueError('Ambiguous frame gap')
            row['gap_s'] = frames/1000+(row['offset_us']-last['offset_us'])*1e-6
            row['predicted_deg'] = float(wrap(row['change_pair_deg']-360*row['gap_s']*last['pair_hz']))
        rows.append(row)
        previous,prev_time,prev_frame = h,meta['host_time'],meta['target']
    good = [r for r in rows if r.get('accepted')]
    if len(good)<10:
        raise ValueError('Too few records')
    s = dict(total=len(rows),accepted=len(good),raw=sum(r['mode'] in ('raw','batch') for r in rows))
    if rows[0]['mode']=='batch':
        timing = json.loads((root/'timing.json').read_text())
        if sum(b['shots'] for b in timing)!=len(rows):
            raise ValueError('Incomplete series')
        s.update(batches=len(timing),duration_s=timing[-1]['elapsed_s'],
                 rate_hz=len(rows)/timing[-1]['elapsed_s'],
                 upload_per_shot_ms=1000*sum(b['upload_s'] for b in timing)/len(rows))
        for key in ('gap_s','change_pair_deg','predicted_deg','change_aligned_deg'):
            s['within_'+key] = float(np.median([abs(r[key]) for r in rows if key in r and r['index']]))
    else:
        for mode in ('raw','compact'):
            s[mode+'_read_ms'] = float(np.median([r['read_ms'] for r in rows if r['mode']==mode]))
        s['upload_ms'] = float(np.median([r['upload_ms'] for r in rows]))
    for key in ('compute_us','change_pair_deg','change_ratio_deg','change_aligned_deg','predicted_deg','spectral_change_deg','gap_s'):
        s[key] = float(np.median(np.abs([r[key] for r in rows if key in r])))
    s['transitions'] = sum('gap_s' in r for r in rows)
    s['device_max_error_deg'] = max(r[k]['check_deg'] for r in good for k in ('sense','reference'))
    s['pilot_sense'] = stats([r['sense']['step_deg'] for r in good])
    s['pilot_pair'] = stats([r['step_deg'] for r in good])
    e = np.array([r['error_deg'] for r in good])
    s['prediction'] = stats(e)
    c = wrap(e-s['prediction']['bias_deg'])
    s['position'] = position_budget(c[8:])
    s['motion'] = displacement(c,np.arange(len(e))>=8)
    return dict(summary=s,records=rows)


def plot(rows, output):
    import matplotlib.pyplot as plt
    plt.style.use('dark_background')
    fig,axes = plt.subplots(1,2,figsize=(11,3.8),layout='constrained')
    for ax,keys,title in zip(axes,[
            [('change_pair_deg','Carrier'),('change_ratio_deg','Chirp / pilot')],
            [('change_aligned_deg','Timing-corrected ratio')]],
            ['Measured phase changes','After removing delay and common phase']):
        for (key,label),color in zip(keys,['#54e1c5','#ffae63']):
            y = np.array([r[key] for r in rows if key in r])
            ax.plot(np.arange(1,len(y)+1),y,'o-',ms=4,color=color,
                    label=f'{label}   |   median |Δ| {np.median(abs(y)):.2f}°')
        ax.set_title(title,loc='left')
        ax.set(xlabel='Adjacent raw capture pair',ylabel='Wrapped change (°)',xticks=[1,5,10,15,18])
        ax.grid(alpha=.15)
        ax.legend(loc='lower center',bbox_to_anchor=(.5,1.12),fontsize=8,ncol=2)
    axes[0].set_ylim(-180,180)
    axes[1].set_ylim(-6,6)
    fig.savefig(output,dpi=150)
    plt.close(fig)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('control',type=Path)
    p.add_argument('series',type=Path)
    p.add_argument('--plot',type=Path)
    args = p.parse_args()
    result = analyze(args.series)
    result['control'] = read(args.control/'80-00')[0]
    if args.plot:
        plot(result['records'],args.plot)
    print(json.dumps(result,indent=2,allow_nan=False))
