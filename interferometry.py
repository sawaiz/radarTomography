"""Stepped-frequency and two-tone interferometry, using simulated data only."""
import numpy as np
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import csv
out=Path('results')
out.mkdir(exist_ok=True)
C=299792458.
f=np.arange(2400,2481)*1e6
rng=np.random.default_rng(42)
def wave(length):
    return np.exp(-2j*np.pi*f*length/C)

def slope(z):
    x=f-f.mean()
    return -C/(2*np.pi)*(np.unwrap(np.angle(z),axis=-1)@x)/(x@x)

def beat(z):
    return z[...,1:]*np.conj(z[...,:-1])

def run():
    # One direct, isolated path and one simultaneous, known-length reference.
    trials=5000
    phi=rng.uniform(-np.pi,np.pi,(trials,len(f)))
    err=lambda:np.exp(1j*rng.normal(0,np.deg2rad(1),(trials,len(f))))
    link=wave(.8); ref=wave(.5)
    common=np.exp(1j*phi)
    measured=link*common*err()
    pilot=ref*common*err()
    calibrated=measured*pilot.conj()*ref
    np.testing.assert_allclose(slope(link),.8)
    np.testing.assert_allclose(slope(link*common*np.conj(ref*common)*ref),.8,atol=1e-12)
    cases={'Coherent':link*err(),'Random retunes':measured,'Simultaneous pilot':calibrated}
    with (out/'phase_precision.csv').open('w',newline='') as h:
        w=csv.writer(h);w.writerow(['case','rms_total_path_error_mm','median_absolute_error_mm'])
        for name,v in cases.items():
            error=1000*(slope(v)-.8)
            row=[name,np.sqrt(np.mean(error**2)),np.median(abs(error))]
            print(row);w.writerow(row)
    # A same-path pair of simultaneous tones. A shared receive LO cancels in
    # their complex product. Relative transmit phase and timing do not.
    t=np.arange(200)/40e6
    df=1e6
    v=link[0]*np.exp(-1j*np.pi*df*t)+link[1]*np.exp(1j*np.pi*df*t)
    power=abs(v)**2
    measured_beat=np.mean(power*np.exp(-2j*np.pi*df*t))
    np.testing.assert_allclose(measured_beat,beat(link)[0],atol=1e-12)
    np.testing.assert_allclose(abs(v*np.exp(1j*.9))**2,power,atol=1e-12)
    # Synthetic scattering example. Loaded and empty are dominated by the direct path.
    with np.load(out/'c3_32_800.npz') as data:
        i=np.flatnonzero((data['tx']==0)&(data['rx']==128))[0]
        np.testing.assert_array_equal(f,data['f_Hz'])
        rec=[data[key][:,i] for key in ('S_empty','S_loaded','delta')]
    print('Apparent total paths from phase slopes (m)',slope(np.array(rec)))
    print('Beat phase for 0.8 m at 1 MHz',np.angle(measured_beat,deg=True))
    fig,ax=plt.subplots(1,2,figsize=(11.8,4.7))
    fig.subplots_adjust(left=.085,right=.97,top=.74,bottom=.22,wspace=.31)
    fig.text(.075,.90,'Interferometry needs a phase reference',weight='bold',size=18,color='#153750')
    fig.text(.075,.825,'0.8 m path in air   /   81 frequencies   /   1° RMS phase noise per measurement',size=11,color='#153750')
    for a in ax:
        a.spines[:].set_visible(False);a.grid(alpha=.22);a.tick_params(length=0)
    ax[0].plot(f/1e9,np.angle(measured[0],deg=True),'.',color='#d67440',label='Arbitrary retune phase')
    ax[0].plot(f/1e9,np.angle(calibrated[0],deg=True),'.',color='#008577',label='After common pilot')
    ax[0].plot(f/1e9,np.angle(link,deg=True),color='#153750',label='True phase')
    ax[0].set(xlabel='Frequency (GHz)',ylabel='Wrapped phase (degrees)',ylim=(-185,185))
    ax[0].legend(frameon=True,fontsize=8,loc='lower center',ncol=2)
    ax[1].plot(1e6*t,power,color='#008577',lw=2,label='Two tones, 1 MHz apart')
    ax[1].plot(1e6*t,abs(v*np.exp(1j*.9))**2,ls='--',color='#153750',label='Same tones, LO shifted by 0.9 rad')
    ax[1].set(xlabel='Time (µs)',ylabel='Envelope power (relative)',ylim=(-.2,5.3))
    ax[1].legend(frameon=False,fontsize=8,loc='upper center')
    fig.text(.075,.05,'The overlap shows common LO phase rejection. Unequal timing or independent transmit phases still change the beat phase.',size=9)
    fig.savefig(out/'interferometry.png',dpi=150)
if __name__=='__main__':run()
