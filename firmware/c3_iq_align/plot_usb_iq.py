"""Plot the saved USB bench captures, with each receiver relative to its own background."""
import argparse
import json
from pathlib import Path
import zlib

import numpy as np
from scipy.signal import stft
from capture_c3_iqalign import decode_words


def signal(path, rx, rate=16, samples=16380):
    report = json.loads((path/'report.json').read_text())
    wire = (path/f'{rx}.raw').read_bytes()
    if (len(wire) != 4*samples or report['rate_msps'] != rate or report['gain'] != 44
            or zlib.crc32(wire) != int(report[rx]['crc32'], 16)):
        raise ValueError(f'Invalid capture {path}/{rx}')
    iq = decode_words(np.frombuffer(wire, '<u4'))
    return iq[:, 0] + 1j*iq[:, 1]


def spectrum(x):
    f, t, z = stft(x, 16, nperseg=96, noverlap=92, nfft=256, return_onesided=False,
                   boundary=None, padded=False)
    return t, np.fft.fftshift(f), np.fft.fftshift(abs(z), axes=0)


def tone_peak(x):
    windows = np.lib.stride_tricks.sliding_window_view(x, 1024)[::64]
    a = abs(np.fft.fft(windows, axis=1))/1024
    freq = np.fft.fftfreq(1024, 1/16)
    a[:, abs(freq) < .2] = 0
    i, j = np.unravel_index(a.argmax(), a.shape)
    return dict(bin_mhz=float(freq[j]), amplitude=float(a[i, j]), window_us=int(i*4))


def plot(paths, output):
    import matplotlib.pyplot as plt
    plt.style.use('dark_background')
    fig, axes = plt.subplots(2, 4, figsize=(13, 5), layout='constrained', sharex=True, sharey=True)
    titles = ['TX disabled', '+1.25 MHz · peak 24', '−1.25 MHz · peak 96', '10 MHz sweep · peak 24']
    for i, rx in enumerate(['rx0', 'rx1']):
        floor = np.median(spectrum(signal(paths[0], rx))[2])
        for j, path in enumerate(paths):
            x = signal(path, rx)
            print(rx, path.name, tone_peak(x), 'max component', max(abs(x.real).max(), abs(x.imag).max()))
            t, f, a = spectrum(x)
            ax = axes[i, j]
            mesh = ax.pcolormesh(t, f, 20*np.log10(np.maximum(a/floor, 1)), cmap='inferno',
                                 vmin=0, vmax=42, shading='auto')
            ax.set(xlim=(350, 600), ylim=(-6, 6))
            if not i:
                ax.set_title(titles[j])
            if not j:
                ax.set_ylabel(f'RX {i+1}  ·  MHz')
    fig.colorbar(mesh, ax=axes, label='dB above median control bin')
    fig.supxlabel('Time from capture start (µs)')
    fig.suptitle('ESP32-C3   /   USB frame +3     •     2.437 GHz     •     80 µs IQ playback')
    fig.savefig(output, dpi=150)
    plt.close(fig)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('paths', type=Path, nargs=4, help='Control, positive tone, negative tone, chirp')
    p.add_argument('output', type=Path)
    args = p.parse_args()
    plot(args.paths, args.output)
