"""Numerical check of a real low-IF receiver. No hardware dependencies."""
from cmath import exp, phase, rect
from math import pi, log10, degrees
from random import Random

FS, IF_HZ, N = 96000, 12500, 192
rng = Random(21)
kernel = [exp(-2j*pi*IF_HZ*i/FS) for i in range(N)]


def phasor(samples):
    return sum(x*k for x,k in zip(samples,kernel))*2/N


def read(h, start, noise=0, ppm=0):
    tone = [rect(.5, start + 2*pi*IF_HZ*i/(FS*(1+ppm*1e-6))) for i in range(N)]
    def channel(gain):
        return phasor([(gain*x).real+rng.gauss(0,noise) for x in tone])
    return channel(h)/channel(1)


if __name__ == '__main__':
    target = rect(.1,.73)
    assert all(abs(read(target,a)-target)<1e-12 for a in range(7))
    errs = [read(target,rng.uniform(-pi,pi),1e-5,20)/target-1 for _ in range(500)]
    print('Synthetic worst phase error (degrees)', max(abs(degrees(phase(1+x))) for x in errs))
    print('RMS complex residual dB',10*log10(sum(abs(x)**2 for x in errs)/len(errs)))
    for ports in (16,32,256):
        for receivers in (1,ports-1):
            # One LO retune and one TX retune in parallel at each tone.
            batches = (ports-2+receivers)//receivers
            print(ports,receivers,'ports, RX lanes, seconds for 41 tones',
                  round(41*(.002+ports*batches*(.001+N/FS)),3))
