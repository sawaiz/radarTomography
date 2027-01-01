"""Direct broadband IQ delay, calibrated frequency sweeps and TUM generic-eval CSV."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np

C = 299792458.


def load_iq(path):
    a = np.load(path, allow_pickle=False)
    if a.ndim == 2 and a.shape[1] == 2 and not np.iscomplexobj(a):
        a = a[:,0].astype(float)+1j*a[:,1].astype(float)
    if a.ndim != 1 or not np.iscomplexobj(a) or not np.isfinite(a).all():
        raise ValueError('Expected complex vector or Nx2 I,Q')
    return a


def iq_delay(reference, observed, fs, cfo_limit=0):
    """Linear matched filter with CFO search. Positive lag means observed is later.
    Both vectors must include the same isolated wideband event with quiet margins.
    """
    if fs<=0 or cfo_limit<0 or min(len(reference),len(observed))<64:
        raise ValueError('Invalid sample rate, search span or waveform')
    x = reference-np.mean(reference[:len(reference)//16])
    y = observed-np.mean(observed[:len(observed)//16])
    n = 1 << (len(x)+len(y)-2).bit_length()
    X = np.fft.fft(x,n)
    freq = np.fft.fftfreq(n)
    power = abs(X)**2
    scale = np.linalg.norm(x)*np.linalg.norm(y)
    if not np.isfinite(scale) or scale==0:
        raise ValueError('Empty or invalid signal')
    rms_bw = np.sqrt(np.average((freq-np.average(freq,weights=power))**2,weights=power))
    if rms_bw < .015 or power.max() > .2*power.sum():
        raise ValueError('Insufficient bandwidth. A tone only gives phase modulo a cycle.')
    t = np.arange(len(y))/fs
    def search(hz):
        spectrum = np.fft.fft(y*np.exp(-2j*np.pi*hz*t),n)*X.conj()
        corr = np.abs(np.fft.ifft(spectrum))
        k = int(corr.argmax())
        return corr[k], k, spectrum, corr
    count = int(np.ceil(4*cfo_limit*len(y)/fs))
    if count>2048:
        raise ValueError('Narrow CFO range or crop to the event')
    hz = max(np.linspace(-cfo_limit,cfo_limit,2*count+1),key=lambda f:search(f)[0])
    if count:
        step = cfo_limit/count
        for _ in range(3):
            grid = np.clip(hz+np.arange(-4,5)*step/4,-cfo_limit,cfo_limit)
            hz = max(grid,key=lambda f:search(f)[0])
            step /= 4
    peak,k,spectrum,corr = search(hz)
    lag = k if k<len(y) else k-n
    # Local sinc interpolation via the Fourier shift theorem.
    if count:
        # Correct integer-peak CFO bias from a fractional lag. Maximize the
        # interpolated correlation, alternating the lag and frequency fits.
        for width in (.5, .05, .005):
            shifts = lag+np.linspace(-width,width,21)
            lag = max(shifts,key=lambda d:abs(np.mean(spectrum*np.exp(2j*np.pi*freq*d))))
            aligned = np.fft.ifft(X*np.exp(-2j*np.pi*freq*lag))[:len(y)]
            product = aligned.conj()*y
            span = cfo_limit/count*width*2
            grid = np.clip(hz+np.linspace(-span,span,41),-cfo_limit,cfo_limit)
            hz = max(grid,key=lambda f:abs(np.sum(product*np.exp(-2j*np.pi*f*t))))
            peak,k,spectrum,corr = search(hz)
    base = spectrum*np.exp(2j*np.pi*freq*lag)
    delta = 0.
    for step in ((.001,.0001) if count else (.1,.01,.001,.0001)):
        shifts = delta+step*np.arange(-6,7)
        vals = [np.mean(base*np.exp(2j*np.pi*freq*d)) for d in shifts]
        best = np.argmax(np.abs(vals))
        delta, value = shifts[best], vals[best]
    corr[(k+np.arange(-3,4))%n]=0
    secondary = float(corr.max()/peak)
    if secondary>.95 or abs(value)/scale < .2:
        raise ValueError('Ambiguous or weak correlation peak')
    return dict(lag_samples=float(lag+delta),delay_ps=float((lag+delta)*1e12/fs),
                cfo_hz=float(hz),phase_deg=float(np.angle(value,deg=True)),
                correlation=float(abs(value)/scale),secondary_ratio=secondary,
                rms_bandwidth_hz=float(fs*rms_bw))


def bracket_delay(reference, observed, fs, starts, length, cfo_limit=0):
    """Two direct calibration bursts straddle the measurement on the same ADC clocks."""
    if (len(starts)!=3 or min(starts)<0 or min(np.diff(starts))<length or
            starts[-1]+length>min(len(reference),len(observed))):
        raise ValueError("Need three complete non-overlapping windows")
    events=[iq_delay(reference[s:s+length],observed[s:s+length],fs,cfo_limit) for s in starts]
    first,mid,last=[e['lag_samples'] for e in events]
    skew=(last-first)/(starts[-1]-starts[0])
    expected=first+skew*(starts[1]-starts[0])
    if abs(skew)>1e-3:
        raise ValueError('Inconsistent clock fit, check association and calibration paths')
    return dict(events=events,relative_sample_rate_ppm=skew*1e6,
                excess_delay_ps=(mid-expected)*1e12/(fs*(1+skew)))


def sweep_delay(f, empty, loaded):
    """Complex channel ratios, already referenced to a coherent monitor per tune."""
    if len(f)<3 or not np.all(np.diff(f)>0) or not np.isfinite([f,empty,loaded]).all():
        raise ValueError('Need ordered finite frequencies and complex responses')
    if np.any(abs(empty)==0) or np.any(abs(loaded)==0):
        raise ValueError('Null response')
    phase = np.unwrap(np.angle(loaded/empty))
    slope, intercept = np.polyfit(f-f.mean(), phase, 1)
    residual = phase-intercept-slope*(f-f.mean())
    return dict(group_delay_ps=float(-slope*1e12/(2*np.pi)),
                phase_rms_deg=float(np.degrees(np.sqrt(np.mean(residual**2)))),
                unwrap_limit_ps=float(5e11/max(np.diff(f))))


def packet_timing(path):
    frames = {}
    with open(path,newline='') as stream:
        for who,what,num,stamp in csv.reader(stream):
            if what not in ('s','r'):
                continue
            frame = frames.setdefault(int(num),{})
            key = who,what
            if key in frame:
                raise ValueError(f'Duplicate timestamp {num} {key}')
            frame[key] = int(stamp)
    good = []
    for num,d in sorted(frames.items()):
        a,b = ('a','b') if num%2==0 else ('b','a')
        if (a,'s') in d and (b,'r') in d:
            good.append((num,a,d[a,'s'],d[b,'r']))
    values = []
    for first,second,third in zip(good,good[1:],good[2:]):
        i,a,t1,t2 = first
        j,b,t3,t4 = second
        k,c,t5,t6 = third
        if a==b or a!=c:
            continue
        ra,rb,da,db = t4-t1,t6-t3,t5-t4,t3-t2
        if min(ra,rb,da,db)<=0:
            continue
        tau = (ra*rb-da*db)/(ra+rb+da+db)
        values.append(dict(ids=[i,j,k],delay_ps=tau,range_m=tau*C*1e-12,
                           a_over_b_ppm=((t5-t1)/(t6-t2)-1 if a=='a' else (t6-t2)/(t5-t1)-1)*1e6))
    if not values:
        raise ValueError('No complete alternating exchange')
    arr = np.array([v['delay_ps'] for v in values])
    return dict(frames=len(frames), incomplete=len(frames)-len(good), exchanges=values,
                median_ps=float(np.median(arr)),sd_ps=float(np.std(arr)),
                lower_decile_median_ps=float(np.median(np.sort(arr)[:int(np.ceil(len(arr)/10))])))


def calibrate_packets(measurement, baseline, known_m):
    """Correct a fixed timestamp bias. Overlapping triples are correlated."""
    if not np.isfinite(known_m) or known_m < 0:
        raise ValueError('Invalid baseline distance')
    bias=baseline['median_ps']*C*1e-12-known_m
    ranges=np.array([v['range_m'] for v in measurement['exchanges']])-bias
    return dict(baseline_exchanges=len(baseline['exchanges']),bias_m=bias,
                median_m=float(np.median(ranges)),p10_m=float(np.percentile(ranges,10)),
                p90_m=float(np.percentile(ranges,90)),
                median_clock_ratio_ppm=float(np.median([v['a_over_b_ppm'] for v in measurement['exchanges']])))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    modes=p.add_subparsers(dest='mode',required=True)
    q=modes.add_parser('iq')
    q.add_argument('reference')
    q.add_argument('observed')
    q.add_argument('--fs',type=float,required=True)
    q.add_argument('--cfo-limit',type=float,default=0)
    q.add_argument('--baseline-ps',type=float)
    q.add_argument('--bracket',type=int,nargs=4,metavar=('FIRST','PROBE','LAST','LENGTH'))
    packets=modes.add_parser('packets')
    packets.add_argument('csv', type=Path)
    packets.add_argument('--calibration',type=Path, help='Separate known-distance TUM capture')
    packets.add_argument('--known-m',type=float, help='Calibration path length in metres')
    modes.add_parser('sweep').add_argument('csv',type=Path)
    args=p.parse_args()
    if args.mode=='iq':
        pair=(load_iq(args.reference),load_iq(args.observed),args.fs)
        if args.bracket:
            result=bracket_delay(*pair,args.bracket[:3],args.bracket[3],args.cfo_limit)
        else:
            result=iq_delay(*pair,args.cfo_limit)
        if args.baseline_ps is not None:
            result['change_ps']=result['excess_delay_ps' if args.bracket else 'delay_ps']-args.baseline_ps
    elif args.mode=='packets':
        result=packet_timing(args.csv)
        if (args.calibration is None)!=(args.known_m is None):
            p.error('supply --calibration and --known-m together')
        if args.calibration is not None:
            if args.csv.samefile(args.calibration):
                p.error('use independent baseline and test acquisitions')
            result['calibration']=calibrate_packets(result,packet_timing(args.calibration),args.known_m)
    else:
        f,i,q,u,v=np.loadtxt(args.csv,delimiter=',',skiprows=1,ndmin=2).T
        result=sweep_delay(f,i+1j*q,u+1j*v)
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__':
    main()
