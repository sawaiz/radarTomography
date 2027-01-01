"""Track two 80 MS/s receiver channels. No interpolation through USB blind intervals."""
from pathlib import Path
import argparse
import json
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.signal import resample_poly
from iqtx import encode, crc
from capture_c3_iqalign import decode_words
from plot_usb_iq import signal
from usb_phase import estimate, wrap, position_budget, displacement

FS = 80e6
N = 3200


def channel(x, model, nominal):
    # Coarse synchronization at 16 MS/s, then resolve lag on the original samples.
    x = x - x[:800].mean()
    coarse = estimate(resample_poly(x,1,5),resample_poly(model,1,5),round(nominal/5))
    lag = round(coarse['lag_us']*80)
    hz = coarse['cfo_hz']
    t = (np.arange(N)-(N-1)/2)/FS

    def pilot(freq):
        return model*np.exp(2j*np.pi*freq*t)

    offsets = np.arange(lag-5,lag+6)
    k = int(offsets[np.argmax(abs(np.lib.stride_tricks.sliding_window_view(x,N)[offsets] @ pilot(hz).conj()))])
    first, second = x[k:k+N],x[k+N:k+2*N]
    fit = minimize_scalar(lambda f:-abs(np.vdot(pilot(f),first)),
                          bounds=(hz-10000,hz+10000),method='bounded')
    m = pilot(fit.x)
    a,b = [np.vdot(m,v)/(np.linalg.norm(m)*np.linalg.norm(v)+1e-20) for v in (first,second)]
    # Eight 5 us complex phase comparisons. Do not fit drift to pilot two.
    chunks = (second*first.conj()).reshape(8,-1).sum(axis=1)
    # Remove the known modulation and first-pilot frequency estimate.
    osc = np.exp(-2j*np.pi*fit.x*(np.arange(2*N)-(N-1)/2)/FS)
    phasors = (x[k:k+2*N]*np.tile(model.conj(),2)*osc).reshape(16,-1).sum(axis=1)
    advance = 360*fit.x*N/FS
    return dict(lag_us=k/80, cfo_hz=float(fit.x), phase_deg=float(np.angle(a,deg=True)),
                residual_deg=float(wrap(np.angle(b*a.conjugate(),deg=True)-advance)),
                corr=[float(abs(a)),float(abs(b))],
                track_deg=np.angle(phasors,deg=True).tolist(),
                blocks_deg=wrap(np.angle(chunks,deg=True)-advance).tolist())


def analyze(path):
    meta = json.loads((path/'report.json').read_text())
    rate, words = encode(json.loads((path/'reference.json').read_text()),meta['peak'])
    if (rate!=80 or len(words)!=6400 or words[:N]!=words[N:] or crc(words)!=meta['crc']
            or meta['peak']!=24 or meta['rx_frame']!=6):
        raise ValueError('Unexpected pilot configuration')
    active = meta['tx']!='disarmed'
    if active and not meta['tx'].startswith('DAC_DONE 80 6400 '):
        raise ValueError('Missing DAC acknowledgement')
    offset = int(meta['tx'].split('offset_us=')[1]) if active else 6060
    iq = decode_words(np.array(words[:N],dtype='<u4'))
    model = iq[:,0]-1j*iq[:,1]
    samples = [signal(path,k,80) for k in ('rx0','rx1')]
    row = dict(name=path.name,active=active,accepted=False,offset_us=offset if active else None)
    if not 16<=offset-6000<=109:
        return dict(row,reason='Insufficient margin for full search')
    a,b = [channel(x,model,80*(offset-6000)) for x in samples]
    peak = float(max(np.max(abs(x.view(float))) for x in samples))
    ok = active and peak<511 and min(a['corr']+b['corr'])>=.5
    track = np.unwrap(np.deg2rad(np.subtract(a['track_deg'],b['track_deg'])))
    return dict(row,track_deg=np.rad2deg(track-track[0]).tolist(),accepted=ok,sense=a,reference=b,peak=peak,
                pair_deg=float(wrap(a['phase_deg']-b['phase_deg'])),
                pair_hz=a['cfo_hz']-b['cfo_hz'],
                blocks_deg=wrap(np.subtract(a['blocks_deg'],b['blocks_deg'])).tolist(),
                error_deg=float(wrap(a['residual_deg']-b['residual_deg'])))


class Tracker:
    """Keep calibration between captures, reset phase lock at every USB gap."""
    def __init__(self):
        self.rows = []
        self.prev = self.ids = None
        self.training = []

    def update(self, path):
        p = path/'report.json'
        prev, rows, ids = self.prev, self.rows, self.ids
        meta = json.loads(p.read_text())
        if ids is not None and meta['ids']!=ids:
            raise ValueError('Roles changed')
        self.ids = meta['ids']
        row = analyze(p.parent)
        if prev is not None and row['accepted'] and rows[-1]['accepted']:
            last = rows[-1]
            # Use host time only to unwrap the shared 11-bit USB frame number.
            host_ms = (meta['host_time']-prev['host_time'])*1000
            diff = (meta['target']-prev['target'])%2048
            frames = diff+2048*round((host_ms-diff)/2048)
            if frames<=0 or abs(host_ms-frames)>100:
                raise ValueError('Ambiguous frame gap')
            dt = frames/1000+(row['offset_us']-last['offset_us'])*1e-6
            change = row['pair_deg']-last['pair_deg']
            row.update(gap_s=dt,change_deg=float(wrap(change)),
                       predicted_error_deg=float(wrap(change-360*dt*last['pair_hz'])),
                       sense_change_deg=float(wrap(row['sense']['phase_deg']-last['sense']['phase_deg'])),
                       residual_change_deg=float(wrap(row['error_deg']-last['error_deg'])))
        if row['accepted']:
            if len(self.training)<8:
                self.training.append(row['error_deg'])
            else:
                row['corrected_deg'] = float(wrap(row['error_deg']-np.median(self.training)))
        rows.append(row)
        self.prev = meta
        return row


def series(root):
    tracker = Tracker()
    for path in sorted(root.glob('*/report.json')):
        tracker.update(path.parent)
    return tracker.rows


def summarize(rows):
    good = [r for r in rows if r['accepted']]
    result = dict(total=len(rows),accepted=len(good))
    if len(good)<10:
        return result
    e = np.array([r['error_deg'] for r in good])
    test = np.arange(len(good))>=8
    bias = float(np.median(e[~test]))
    corrected = wrap(e-bias)
    single = np.array([r['sense']['residual_deg'] for r in good])
    result.update(sense_only_corrected_deg=float(np.median(abs(wrap(single[test]-np.median(single[~test]))))),
                  bias_deg=bias,median_deg=float(np.median(abs(e))),
                  test_median_deg=float(np.median(abs(e[test]))),
                  corrected_deg=float(np.median(abs(corrected[test]))),
                  corrected_p90_deg=float(np.percentile(abs(corrected[test]),90)),
                  corrected_rms_deg=float(np.sqrt(np.mean(corrected[test]**2))),
                  motion=displacement(corrected,test),position=position_budget(corrected[test]),
                  lag_std_ns=float(np.std([1000*(r['sense']['lag_us']-r['reference']['lag_us']) for r in good])))
    for key in ('gap_s','sense_change_deg','change_deg','predicted_error_deg','residual_change_deg'):
        values = [abs(r[key]) for r in good if key in r]
        if values:
            result['median_'+key] = float(np.median(values))
    return result


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('control',type=Path)
    p.add_argument('active',type=Path)
    args = p.parse_args()
    rows = series(args.active)
    print(json.dumps(dict(summary=summarize(rows),control=series(args.control),records=rows),
                     indent=2,allow_nan=False))
