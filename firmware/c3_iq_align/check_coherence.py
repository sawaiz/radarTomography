"""Cross-turn repeatability of a receiver pair's L-LTF spectrum, USB C3 runs."""
import argparse
import json
from pathlib import Path
import zlib

import numpy as np
from capture_c3_iqalign import decode_words
from rotate_iq import N

K = np.r_[np.arange(-26, 0), np.arange(1, 27)]
TRAIN = K % 2 == 0


def spectrum(words, fit):
    """Average two 3.2 us L-LTF symbols. Keep packet phase, remove CFO and fractional lag."""
    rate = fit['rate_msps']
    if rate not in (40, 80):
        raise ValueError('Need integer samples per OFDM symbol and all 52 tones')
    n = round(3.2 * rate)
    start = fit['ltf_sample'] + 1.6*rate
    i = int(start)
    if i < 0 or i + 2*n > len(words):
        raise ValueError('Incomplete training symbols')
    iq = decode_words(words[i:i + 2*n])
    t = np.arange(2*n) + i - fit['ltf_sample']
    x = (iq[:, 0] + 1j*iq[:, 1]) * np.exp(-2j*np.pi*fit['cfo_hz']*t/(rate*1e6))
    return np.fft.fft(x.reshape(2, n).mean(axis=0))[K] * np.exp(2j*np.pi*K*(start-i)/n)


def compare_turns(pairs):
    """First accepted pair is the baseline. Fit one rotation on even tones only."""
    z = np.asarray(pairs)
    if len(z) < 3 or not np.isfinite(z).all() or np.any(abs(z) == 0):
        raise ValueError('Need three or more complete, nonzero spectra')
    z = z / abs(z)
    delta = z[1:] * z[0].conj()
    ref = delta[:, TRAIN].mean(axis=1)
    held = delta[:, ~TRAIN]
    corrected = held * np.exp(-1j*np.angle(ref[:, None]))
    def median_error(a):
        return round(float(np.median(abs(np.angle(a, deg=True)))), 3)
    return dict(comparisons=len(delta), raw_deg=median_error(held),
                relative_deg=median_error(corrected),
                min_reference_concentration=round(float(min(abs(ref))), 3))


def replay(folder):
    run = json.loads((folder/'session.json').read_text())
    if not run['complete'] or len(run['boards']) != 3:
        raise ValueError('Expected complete three-board rotation')
    pairs = {k: [] for k in 'ABC'}
    for i, slot in enumerate(run['slots']):
        if not slot['ok']:
            continue
        tx = slot['tx']
        if tx != 'ABC'[i % 3] or slot['rx'] != sorted(set('ABC') - {tx}):
            raise ValueError('Unexpected role order')
        spectra = []
        for k in slot['rx']:
            data = (folder/f'{i//3:03}-{tx}'/f'{k}.raw').read_bytes()
            fit = slot['captures'][k]
            if len(data) != 4*N or zlib.crc32(data) != int(fit['crc32'], 16):
                raise ValueError('Bad capture')
            spectra.append(spectrum(np.frombuffer(data, dtype='<u4'), fit))
        pairs[tx].append(spectra[1]*spectra[0].conj())
    return {tx: compare_turns(rows) for tx, rows in pairs.items()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folders', type=Path, nargs='+')
    for folder in parser.parse_args().folders:
        print(folder.name, json.dumps(replay(folder)))
