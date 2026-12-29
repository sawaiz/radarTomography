"""Matched synthetic two-receiver IQ trials and a separate packet-window stress test."""
import argparse
from pathlib import Path
import json
import numpy as np
from rotate_iq import LEAD_US,N,SIGNS,estimate,compare,payload_match

RATES=tuple(LEAD_US)
GRID=400  # samples/us, divisible by all three ADC rates
TIME=np.arange(-9*GRID,42*GRID)/GRID


def waveform(rng):
    # Identical continuous signal for both observers at all rates. Use an
    # independent high-rate IFFT, a short periodic prefix and data-like OFDM.
    def symbol(signs):
        spectrum=np.zeros(1280,complex)
        spectrum[np.arange(-26,27)]=signs
        return np.fft.ifft(spectrum)*1280/np.sqrt(52)
    long=symbol(SIGNS)
    short=symbol(np.where((np.arange(-26,27)%4==0)&(SIGNS!=0),2*SIGNS,0))
    data=[symbol(rng.choice([-1,1],53)*(SIGNS!=0)) for i in range(9)]
    return np.concatenate([np.zeros(GRID),np.tile(short[:320],10),
        long[-640:],long,long,*[np.r_[v[-320:],v] for v in data]])[:len(TIME)]


def noise(rng):
    # Same continuous, fixed bandwidth noise realization for every rate.
    f=np.fft.fftfreq(len(TIME),1/GRID)
    spectrum=rng.normal(size=f.size)+1j*rng.normal(size=f.size)
    spectrum[abs(f)>7.8]=0
    v=np.fft.ifft(spectrum)
    return v/np.sqrt(np.mean(abs(v)**2))


def capture(x,rate,offset,phase,cfo,ppm):
    t=np.arange(N)/(rate*(1+ppm*1e-6))-(LEAD_US[rate]+8+offset)
    sel=(t>=TIME[0])&(t<=TIME[-1])
    raw=np.zeros(N,complex)
    raw[sel]=np.interp(t[sel],TIME,x)*np.exp(1j*(np.deg2rad(phase)+2*np.pi*cfo*t[sel]*1e-6))
    bits=lambda y: np.clip(np.rint(y*50),-512,511).astype('i4')&1023
    return (bits(raw.real)|(bits(-raw.imag)<<10)|(42<<20)).astype('<u4')


def trials(count,seed,echo):
    rng=np.random.default_rng(seed)
    clock_rng=np.random.default_rng(seed+1)
    errors={r:{} for r in RATES}
    for i in range(count):
        signal=waveform(rng)
        ppm=clock_rng.uniform(-10,10,2)
        offset=rng.uniform(30,80)+rng.uniform(-3,3,2)
        phase=rng.uniform(-180,180,2)
        cfo=rng.uniform(-100000,100000,2)
        traces=[]
        for j in range(2):
            delay=rng.uniform(.025,.110)
            gain=.25*np.exp(1j*rng.uniform(-np.pi,np.pi))
            x=signal+noise(rng)*.1
            if echo:
                x+=gain*np.interp(TIME-delay,TIME,signal)
            traces.append(x)
        for rate in RATES:
            words=[capture(traces[j],rate,offset[j],phase[j],cfo[j],ppm[j]) for j in range(2)]
            try:
                fits=[estimate(w,rate) for w in words]
                if payload_match(words,fits)<.35:
                    continue
            except ValueError:
                continue
            difference=compare(*fits)
            # Separate interpolation error on the local sample grids from
            # error against elapsed physical time with unknown sample skew.
            grid=(LEAD_US[rate]+8+offset)*(1+ppm*1e-6)
            errors[rate][i]=[difference['local_lag_ns']-1000*(grid[1]-grid[0]),
                difference['local_lag_ns']-1000*(offset[1]-offset[0]),
                (difference['phase_deg']-phase[1]+phase[0]+180)%360-180,
                difference['relative_cfo_hz']-(cfo[1]-cfo[0])]
    common=sorted(set.intersection(*(set(row) for row in errors.values())))
    if not common:
        raise RuntimeError('no shared valid trials')
    result={}
    for r in RATES:
        e=np.array([errors[r][i] for i in common])
        result[r]=dict(valid=len(errors[r]),paired=len(common),
            **dict(zip(['grid_rmse_ns','lag_rmse_ns','phase_rmse_deg','cfo_rmse_hz'],np.sqrt(np.mean(e**2,axis=0)))))
    return result


def windows(seed):
    # Illustrative latency assumptions, independent of the estimator trials.
    rng=np.random.default_rng(seed)
    output={}
    for mode,wait in [('light',rng.uniform(0,60,(100000,1))),
                      ('variable',rng.uniform(0,160,(100000,1)))]:
        latency=wait+rng.normal(0,12,(100000,2))
        output[mode]={}
        for r,lead in LEAD_US.items():
            def hit(l):
                t=l+latency
                return float(np.mean(((t>=0)&(t+48<=N/r)).all(axis=1)))
            output[mode][r]=dict(original=hit(400),updated=hit(lead))
    return output


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--trials',type=int,default=200)
    p.add_argument('--seed',type=int,default=2412)
    p.add_argument('--output',type=Path)
    args=p.parse_args()
    result=dict(seed=args.seed,trials=args.trials,lead_us=LEAD_US,windows=windows(args.seed),
                direct=trials(args.trials,args.seed,False),echo=trials(args.trials,args.seed,True))
    output=json.dumps(result,indent=2,allow_nan=False)+'\n'
    print(output)
    if args.output:
        args.output.write_text(output)
