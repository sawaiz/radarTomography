"""Reproducible timing precision screen with a common broadband event, two IQ receivers."""
import json
import numpy as np
from path_timing import iq_delay

FS = 40e6
N = 1024
T = np.arange(N)/FS
F = np.fft.fftfreq(N,1/FS)
TRUE_PS = 500
OFFSET = 12000


def simulate(trials=36):
    rng = np.random.default_rng(17)
    signal = np.zeros(N,complex)
    signal[192:832] = rng.normal(size=640)+1j*rng.normal(size=640)
    spectrum = np.fft.fft(signal)*(abs(F)<9e6)
    spectrum *= 80/np.std(np.fft.ifft(spectrum)[192:832])
    def path(ps):
        return np.fft.ifft(spectrum*np.exp(-2j*np.pi*F*ps*1e-12))
    def radio(x,snr):
        noise = (rng.normal(size=N)+1j*rng.normal(size=N))*80/(np.sqrt(2)*10**(snr/20))
        q=x+noise
        def adc(v):
            return np.clip(np.round(v),-511,511)
        return adc(q.real)+1j*adc(q.imag)
    result = {}
    for name,echo in [('direct',0),('static_echo',.25),('changed_echo',.25)]:
        result[name]={}
        for snr in (10,20,30,40):
            errors=[]
            rejected=0
            for _ in range(trials):
                # Fixed trigger and channel offset within a pair, independent RX noise.
                base=rng.uniform(3,5)*1e12/FS
                delays=[]
                for step in (0,TRUE_PS):
                    phi=.4+(.45 if step and name=='changed_echo' else 0)
                    s=path(base+step)+echo*np.exp(1j*phi)*path(base+step+18000)
                    y=radio(s*np.exp(2j*np.pi*OFFSET*T+1j*rng.uniform(-np.pi,np.pi)),snr)
                    x=radio(path(0),snr)
                    try:
                        delays.append(iq_delay(x,y,FS,20000)['delay_ps'])
                    except ValueError:
                        rejected+=1
                        break
                if len(delays)==2:
                    errors.append(delays[1]-delays[0]-TRUE_PS)
            result[name][snr]=dict(rejected=rejected,median_bias_ps=round(float(np.median(errors)),2),
                p90_abs_error_ps=round(float(np.percentile(np.abs(errors),90)),2),
                correct_direction=round(float(np.mean(np.array(errors)>-TRUE_PS)),3))
    return dict(note='Synthetic, 40 MS/s, 18 MHz occupied bandwidth, 10-bit IQ, 12 kHz CFO, 18 ns echo. Same start offset within each pair, no ADC drift.',trials=trials,step_ps=TRUE_PS,results=result)


if __name__=='__main__':
    print(json.dumps(simulate(),indent=2,allow_nan=False))
