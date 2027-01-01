"""Estimate local Wi-Fi L-LTF time, CFO and phase from C3 ADC words."""
import numpy as np
from scipy.optimize import minimize
from functools import lru_cache
from scipy.fft import fft, ifft, next_fast_len
from capture_c3_iqalign import decode_words

LEAD_US = {16:400, 40:120, 80:32}
FS = 16e6  # legacy default
N = 16380
# IEEE 802.11 legacy long training sequence, subcarriers -26 through 26.
SIGNS = np.array([1,1,-1,-1,1,1,-1,1,-1,1,1,1,1,1,1,-1,-1,1,1,-1,1,-1,1,1,1,1,
                  0,1,-1,-1,1,1,-1,1,-1,1,-1,-1,-1,-1,-1,1,1,-1,-1,1,-1,1,-1,1,1,1,1])
K = np.arange(-26, 27)

@lru_cache(maxsize=3)
def basis(rate):
    if rate not in LEAD_US:
        raise ValueError('unsupported sample rate')
    t=np.arange(8*rate)
    a=np.exp(2j*np.pi*np.outer(t/(rate*1e6)-1.6e-6,K*312500))*SIGNS
    if rate==16:
        a[:,[0,-1]]=0  # outer pair above Nyquist
    return t,a/np.sqrt(50 if rate==16 else 52)


def template(delay=0,rate=16):
    _,a=basis(rate)
    return (a*np.exp(-2j*np.pi*K*312500*delay/(rate*1e6))).sum(axis=1)


@lru_cache(maxsize=4)
def search_bank(rate,delay):
    t,_=basis(rate)
    ref=template(delay,rate)
    models=ref*np.exp(2j*np.pi*np.outer(np.arange(-200,201,40)*1000,t/(rate*1e6)))
    return fft(models[:,::-1].conj(),next_fast_len(N+len(t)-1))


def estimate(words,rate=16, *, pair=False):
    T,_=basis(rate)
    FS=rate*1e6
    iq = decode_words(words)
    if len(iq) != N or np.abs(iq).max() >= 511:
        raise ValueError("short or clipped capture")
    if np.ptp((words >> 20) & 255):
        raise ValueError("gain changed")
    x = iq[:,0] + 1j*iq[:,1]
    x -= x.mean()
    cumulative=np.r_[0,np.cumsum(abs(x)**2)]
    energy=cumulative[len(T):]-cumulative[:-len(T)]
    if energy.max() <= 0:
        raise ValueError("flat capture")
    ref = template(rate=rate)
    denom = np.sqrt(np.maximum(energy,1) * np.vdot(ref,ref).real)
    score = np.zeros(len(energy))
    coarse = np.zeros_like(score)
    # At 16 MS/s the main lobe is only about one sample wide. Search
    # half-sample templates too, before rejecting weak or ambiguous peaks.
    spectrum=fft(x,next_fast_len(N+len(T)-1))
    shift=np.zeros_like(score)
    for delay in ([0,.5] if rate==16 else [0]):
        for khz,model in zip(range(-200,201,40),search_bank(rate,delay)):
            quality=abs(ifft(spectrum*model)[len(T)-1:N])/denom
            better=quality>score
            coarse[better]=khz
            shift[better]=delay
            score=np.maximum(score,quality)
    peaks = []
    for _ in range(2 if pair else 1):
        n = int(score.argmax())
        if score[n] < .42 or n < len(T) or n+40*rate > N:
            raise ValueError("missing or truncated L-LTF")
        peaks.append((n, score[n]))
        score[max(0,n-len(T)):n+len(T)+1] = 0
    if score.max() > .8*peaks[-1][1]:
        raise ValueError("ambiguous packet")
    if pair and abs(peaks[0][0]-peaks[1][0]) < 80*rate:
        raise ValueError("overlapping pilots")
    fits = [_fit(n,x,energy,shift,coarse,rate) for n,_ in sorted(peaks)]
    return fits if pair else fits[0]


def _fit(n,x,energy,shift,coarse,rate):
    T,_=basis(rate)
    FS=rate*1e6
    y = x[n:n+len(T)]

    def matched(v):
        delay, khz = v
        model = template(delay,rate)*np.exp(2j*np.pi*khz*1000*(T-delay)/FS)
        power = np.vdot(model,model).real
        z = np.vdot(model,y)/power
        return z, abs(z)*np.sqrt(power/energy[n])

    fit = minimize(lambda v: -matched(v)[1], [shift[n],coarse[n]], method='L-BFGS-B',
                   bounds=[(-.85,.85),(-220,220)], options={'ftol':1e-12})
    frac, khz = fit.x
    z, quality = matched(fit.x)
    if not fit.success or quality < .55 or abs(frac) >= .849 or abs(khz) >= 219.99:
        raise ValueError("poor training fit")
    return dict(rate_msps=rate, ltf_sample=n+frac, ltf_us=(n+frac)*1e6/FS,
                cfo_hz=khz*1000, phase_deg=np.angle(z,deg=True),
                magnitude_adc=abs(z), quality=quality)


def compare(a,b):
    """Receiver B minus A, using the same packet. Neither epoch nor LO is shared."""
    phase = (b['phase_deg']-a['phase_deg']+180)%360-180
    return dict(local_lag_ns=(b['ltf_us']-a['ltf_us'])*1000,
                phase_deg=phase, relative_cfo_hz=b['cfo_hz']-a['cfo_hz'],
                amplitude_db=20*np.log10(b['magnitude_adc']/a['magnitude_adc']))


def payload_match(words, fits):
    """Confirm shared data after the common preamble and SIGNAL symbol."""
    rate=fits[0]['rate_msps']
    if fits[1]['rate_msps']!=rate:
        raise ValueError("mixed sample rates")
    parts=[]
    for raw,fit in zip(words,fits):
        iq=decode_words(raw)
        x=iq[:,0]+1j*iq[:,1]
        u=np.arange(13*rate,37*rate)
        t=fit['ltf_sample']+u
        y=np.interp(t,np.arange(N),x-x.mean())*np.exp(-2j*np.pi*fit['cfo_hz']*u/(rate*1e6))
        parts.append(y)
    a,b=parts
    return float(abs(np.vdot(a,b))/max(1,np.linalg.norm(a)*np.linalg.norm(b)))
