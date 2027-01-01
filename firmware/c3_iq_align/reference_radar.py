"""Per-packet reference cancellation, or delay/Doppler for a coherent IQ pair."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.signal import correlate
from capture_c3_iqalign import decode_words


def power(x):
    return float(np.vdot(x, x).real)


def db(p):
    return float(10*np.log10(max(1e-16, p)))


def align(raw, fit, start_us=13):
    """Resample relative to L-LTF start and remove the individual CFO."""
    rate = fit["rate_msps"]
    iq = decode_words(raw)
    x = iq[:, 0] + 1j*iq[:, 1]
    u = np.arange(start_us*rate, 37*rate)
    t = fit["ltf_sample"] + u
    if t[0] < 0 or t[-1] > len(x)-1:
        raise ValueError("Incomplete payload")
    y = np.interp(t, np.arange(len(x)), x-x.mean())
    return y * np.exp(-2j*np.pi*fit["cfo_hz"]*u/(rate*1e6))


def cancel(x, y, train):
    """Fit one complex direct path. Avoid a multi-tap fit erasing nearby echoes."""
    a, b = x[:train], y[:train]
    if min(power(a), power(b)) <= 0:
        raise ValueError("Missing signal")
    gain = np.vdot(a, b)/power(a)
    return y - gain*x


def packet_pair(x, y, rate, training=None):
    half = len(x)//2
    residual = cancel(x, y, half)[half:]
    a, b = x[half:], y[half:]
    total = power(b)
    if min(total, power(a)) <= 0:
        raise ValueError("Missing validation payload")
    metrics = {}
    if training is not None:
        # Residual phase slope between L-LTF (center 4 us) and first
        # payload half (center 19 us). Never fit on the 25–37 us verdict.
        early = np.vdot(*training)
        late = np.vdot(x[:half], y[:half])
        if abs(early) == 0 or abs(late) == 0:
            raise ValueError("Missing phase reference")
        slope = np.angle(late * early.conjugate()) / 15
        predicted = b - residual
        corrected = predicted * np.exp(1j*slope*((np.arange(len(a))+.5)/rate + 6))
        metrics = dict(
            scalar_suppression_db=round(-db(power(residual)/total), 2),
            residual_cfo_hz=float(slope*1e6/(2*np.pi)),
            scalar_error_deg=float(np.angle(np.vdot(predicted, b), deg=True)),
            corrected_error_deg=float(np.angle(np.vdot(corrected, b), deg=True)))
        residual = b - corrected
    # Keep a fixed overlap for all candidate lags. Positive means later in y.
    span = rate
    kernel = a[span:-span]
    def profile(v):
        z = correlate(v, kernel, mode="valid")
        return [round(db(abs(q)**2/(power(kernel)*total)), 2) for q in z]
    return dict(**metrics, suppression_db=round(-db(power(residual)/total), 2),
                raw_db=profile(b), residual_db=profile(residual))


def packet_report(labels, raw, fits, rate):
    signals = [align(w, f, 0) for w, f in zip(raw, fits)]
    pairs = {}
    for i, ref in enumerate(signals):
        for j in range(i+1, len(signals)):
            obs = signals[j]
            pairs[labels[i]+labels[j]] = packet_pair(
                ref[13*rate:], obs[13*rate:], rate, (ref[:8*rate], obs[:8*rate]))
    return pairs


def ambient(reference, observed, rate, center):
    """Two receive-only CAP records of a common long legacy Wi-Fi frame."""
    from rotate_iq import estimate, payload_match, compare, N
    if reference.samefile(observed):
        raise ValueError("Provide two different receivers' recordings")
    if any(p.stat().st_size != 4*N for p in (reference, observed)):
        raise ValueError("Expected 16,380 words per receiver")
    raw = [np.fromfile(p, dtype="<u4") for p in (reference, observed)]
    fits = [estimate(w, rate) for w in raw]
    confidence = payload_match(raw, fits)
    if confidence < .35:
        raise ValueError("No matching payload")
    slot = dict(ok=True, tx="external", rx=["A", "B"], payload_match=confidence,
                captures=dict(zip("AB", fits)), second_minus_first=compare(*fits),
                reference_pairs=packet_report("AB", raw, fits, rate))
    return dict(boards={"A":"reference","B":"surveillance"}, rate_msps=rate,
                center_mhz=center, slots=[slot], source="receive-only")


def coherent_map(x, y, fs, max_lag, block):
    """Zero-delay direct cancellation then block cross-ambiguity. Input must
    already share a sample clock, carrier reference and aligned direct path.
    """
    if (not np.isfinite(fs) or fs <= 0 or x.shape != y.shape or x.ndim != 1
            or not np.isfinite(x).all() or not np.isfinite(y).all()
            or block < 2 or not 0 < max_lag < block or len(x) < 8*block):
        raise ValueError("Need aligned finite IQ vectors, 0 < lag < block and >=8 blocks")
    n = len(x)//block
    x, y = x[:n*block], y[:n*block]
    r = cancel(x, y, len(x))
    # Overlap reference blocks so echoes across a block boundary remain valid.
    pad = np.pad(x, (max_lag, 0))
    corr = np.array([correlate(r[i:i+block], pad[i:i+block+max_lag],
                               mode="valid") for i in range(0, len(x), block)])
    window = np.hanning(n)
    spectrum = np.fft.fftshift(np.fft.fft(corr * window[:, None], axis=0), axes=0)
    freq = np.fft.fftshift(np.fft.fftfreq(n, block/fs))
    p = abs(spectrum)**2 / (power(x)*power(y)*window.mean()**2)
    if not np.any(p > 1e-16):
        raise ValueError("No residual after cancellation")
    row, col = np.unravel_index(p.argmax(), p.shape)
    summary = dict(peak_excess_delay_us=float(col*1e6/fs), peak_doppler_hz=float(freq[row]),
                   bin_hz=fs/(n*block), suppression_db=-db(power(r)/power(y)),
                   peak_db=db(p[row, col]))
    return summary, freq, 10*np.log10(np.maximum(p, 1e-16))


def demo():
    rng = np.random.default_rng(2412)
    fs = 256000
    x = rng.normal(size=fs)+1j*rng.normal(size=fs)
    t = np.arange(fs)/fs
    delayed = np.r_[np.zeros(13), x[:-13]]
    y = (2+.2j)*x + .02*delayed*np.exp(2j*np.pi*37*t)
    y += .05*(rng.normal(size=fs)+1j*rng.normal(size=fs))
    return x, y, fs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--packet", nargs=2, type=Path, metavar=("REF_RAW", "OBS_RAW"))
    parser.add_argument("--rate-msps", type=int, choices=[16,40,80])
    parser.add_argument("--center-mhz", type=int)
    mode.add_argument("--coherent", nargs=2, type=Path, metavar=("REF_NPY", "OBS_NPY"))
    parser.add_argument("--fs", type=float)
    parser.add_argument("--max-lag", type=int, default=64)
    parser.add_argument("--block", type=int, default=256)
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    if args.packet:
        if not args.rate_msps or not args.center_mhz:
            parser.error("--packet requires --rate-msps and --center-mhz")
        report = ambient(*args.packet, args.rate_msps, args.center_mhz)
        text = json.dumps(report, indent=2, allow_nan=False)
        if args.save:
            with args.save.open("x") as stream:
                stream.write(text+"\n")
        else:
            print(text)
        raise SystemExit
    if args.coherent:
        from path_timing import load_iq
        if not args.fs:
            parser.error("--coherent requires --fs in Hz")
        x, y = map(load_iq, args.coherent)
        fs = args.fs
    else:
        x, y, fs = demo()
    report, f, image = coherent_map(x, y, fs, args.max_lag, args.block)
    report["source"] = "coherent input" if args.coherent else "simulation"
    print(json.dumps(report, indent=2))
    if args.save:
        np.savez_compressed(args.save, doppler_hz=f, excess_delay_us=np.arange(image.shape[1])*1e6/fs,
                            power_db=image)
