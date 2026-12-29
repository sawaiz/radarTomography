"""Ideal frequency translation check. MHz and microseconds. No RF hardware."""
import numpy as np


def main():
    fc = 2437
    fs = 12_000
    t = np.arange(fs) / fs  # 1 us, 1 MHz bins
    tone = lambda f, p=0: np.cos(2*np.pi*f*t+p)
    def read(wave, f):
        return 2*np.mean(wave*np.exp(-2j*np.pi*f*t))

    # Three tones represent a packet. Keep the upper and lower tones distinct.
    offsets = [-8, 0, 7]
    radio = sum(tone(fc+k, .1*k) for k in offsets)
    for target in [256, 512, 650, 915]:
        lo = fc - target
        print(f'{target} MHz, LO {lo} MHz, half LO {lo/2} MHz, RX image {fc+lo} MHz')
        for phase in [0, .37, 1.8]:
            # Ideal selection of second harmonic of a squared pump.
            pump = 2*tone(lo/2, phase)**2-1
            mixed = 2*radio*pump
            returned = np.zeros_like(t)
            for k in offsets:
                z = read(mixed, target+k)
                assert abs(z-read(radio, fc+k)*np.exp(-2j*phase)) < 1e-10
                # Ideal filter and a test path with 0.1 gain and 0.63 rad shift.
                returned += .1*abs(z)*tone(target+k, np.angle(z)+.63)
            up = 2*returned*pump
            for k in offsets:
                assert abs(read(up, fc+k)/read(radio, fc+k)-.1*np.exp(.63j)) < 1e-10
    print('Passed ideal common-pump round trip for all bins.')


if __name__ == '__main__':
    main()
