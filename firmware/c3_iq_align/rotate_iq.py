"""Estimate local Wi-Fi L-LTF time, CFO and phase from C3 ADC words."""
import numpy as np
from scipy.optimize import minimize
from scipy.signal import correlate
from capture_c3_iqalign import decode_words

FS = 16e6
N = 16380
# IEEE 802.11 legacy long training sequence, subcarriers -26 through 26.
SIGNS = np.array([1,1,-1,-1,1,1,-1,1,-1,1,1,1,1,1,1,-1,-1,1,1,-1,1,-1,1,1,1,1,
                  0,1,-1,-1,1,1,-1,1,-1,1,-1,-1,-1,-1,-1,1,1,-1,-1,1,-1,1,-1,1,1,1,1])
K = np.arange(-26, 27)
T = np.arange(128)
# 1.6 us guard followed by two 3.2 us training symbols. Fit inner tones
# because the outermost pair lies above Nyquist at the C3's 16 MS/s.
A = np.exp(2j*np.pi*np.outer(T/FS - 1.6e-6, K*312500)) * SIGNS
A[:, [0,-1]] = 0


def template(delay=0):
    return (A * np.exp(-2j*np.pi*K*312500*delay/FS)).sum(axis=1)/np.sqrt(50)


def estimate(words):
    iq = decode_words(words)
    if len(iq) != N or np.abs(iq).max() >= 511:
        raise ValueError("short or clipped capture")
    if np.ptp((words >> 20) & 255):
        raise ValueError("gain changed")
    x = iq[:,0] + 1j*iq[:,1]
    x -= x.mean()
    energy = np.convolve(abs(x)**2, np.ones(len(T)), 'valid')
    if energy.max() <= 0:
        raise ValueError("flat capture")
    ref = template()
    denom = np.sqrt(np.maximum(energy,1) * np.vdot(ref,ref).real)
    score = np.zeros(len(energy))
    coarse = np.zeros_like(score)
    for khz in range(-200,201,40):
        model = ref*np.exp(2j*np.pi*khz*1000*T/FS)
        quality = abs(correlate(x,model,'valid',method='fft'))/denom
        coarse[quality>score] = khz
        score = np.maximum(score,quality)
    n = int(score.argmax())
    if score[n] < .42 or n < 128 or n+640 > N:
        raise ValueError("missing or truncated L-LTF")
    if score[np.abs(np.arange(len(score))-n)>128].max() > .8*score[n]:
        raise ValueError("ambiguous packet")
    y = x[n:n+128]

    def matched(v):
        delay, khz = v
        model = template(delay)*np.exp(2j*np.pi*khz*1000*(T-delay)/FS)
        power = np.vdot(model,model).real
        z = np.vdot(model,y)/power
        return z, abs(z)*np.sqrt(power/energy[n])

    fit = minimize(lambda v: -matched(v)[1], [0,coarse[n]], method='L-BFGS-B',
                   bounds=[(-.85,.85),(-220,220)], options={'ftol':1e-12})
    frac, khz = fit.x
    z, quality = matched(fit.x)
    if not fit.success or quality < .55 or abs(frac) >= .849 or abs(khz) >= 219.99:
        raise ValueError("poor training fit")
    return dict(ltf_sample=n+frac, ltf_us=(n+frac)*1e6/FS,
                cfo_hz=khz*1000, phase_deg=np.angle(z,deg=True),
                magnitude_adc=abs(z), quality=quality)


def compare(a,b):
    """Receiver B minus A, using the same packet. Neither epoch nor LO is shared."""
    phase = (b['phase_deg']-a['phase_deg']+180)%360-180
    return dict(local_lag_ns=(b['ltf_sample']-a['ltf_sample'])*1e9/FS,
                phase_deg=phase, relative_cfo_hz=b['cfo_hz']-a['cfo_hz'],
                amplitude_db=20*np.log10(b['magnitude_adc']/a['magnitude_adc']))


def payload_match(words, fits):
    """Confirm shared data after the common preamble and SIGNAL symbol."""
    parts=[]
    for raw,fit in zip(words,fits):
        iq=decode_words(raw)
        x=iq[:,0]+1j*iq[:,1]
        u=np.arange(208,592)
        t=fit['ltf_sample']+u
        y=np.interp(t,np.arange(N),x-x.mean())*np.exp(-2j*np.pi*fit['cfo_hz']*u/FS)
        parts.append(y)
    a,b=parts
    return float(abs(np.vdot(a,b))/max(1,np.linalg.norm(a)*np.linalg.norm(b)))
