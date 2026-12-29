"""Summarize complete overnight triplets, including while the queue runs."""
import argparse
import csv
import re
from pathlib import Path
import numpy as np


def read_case(path):
    with np.load(path / 'field.npz') as data:
        case = {k: data[k] for k in ('tx', 'rx', 'pol', 'f_GHz', 'nodes_mm', 'iq', 'elapsed', 'time_s', 'field')}
    if case['iq'].shape != (13, 255, 2) or not np.isfinite(case['iq']).all():
        raise ValueError(f'Invalid spectrum in {path}')
    log = (path / 'run.log').read_text(errors='replace').lower()
    energy = re.findall(r'energy:.*?\(\s*(-\s*[0-9.]+)\s*db\)', log)
    case['decay'] = bool(energy and float(energy[-1].replace(' ', '')) <= -30)
    return case


def match_windows(cases):
    """Use exactly the same detector samples in each DFT. Never pad missing tails."""
    lengths = [len(d['time_s']) for d in cases]
    n = min(lengths)
    t = cases[0]['time_s'][:n]
    if n < 2 or not np.isfinite(t).all() or not np.all(np.diff(t) > 0):
        raise ValueError("Invalid time axis")
    for d, count in zip(cases, lengths):
        if (not np.array_equal(t, d['time_s'][:n]) or
                d['field'].shape != (len(d['rx']), count, 2)):
            raise ValueError("Detector samples are not aligned")
        basis = np.exp(-2j*np.pi*1e9*np.outer(d['f_GHz'], t))
        d['iq'] = np.einsum('ft,rtp->frp', basis, d['field'][:, :n])*np.mean(np.diff(t))
        if not np.isfinite(d['iq']).all():
            raise ValueError("Invalid waveform")
    return n, lengths


def summarize(root):
    rows, times = [], []
    for path in sorted((root / 'runs').glob('low_*_torso')):
        paths = [path.with_name(path.name[:-5] + s) for s in ('torso', 'insert', 'empty')]
        if not all((p / 'field.npz').exists() for p in paths):
            continue
        a, b, e = cases = list(map(read_case, paths))
        for key in ('tx', 'rx', 'pol', 'f_GHz', 'nodes_mm'):
            if any(not np.array_equal(a[key], d[key]) for d in (b, e)):
                raise ValueError(f'Mismatched {key} for {path}')
        n, lengths = match_windows(cases)
        times.append(sum(float(d['elapsed']) for d in cases))
        change = b['iq'] - a['iq']
        scatter = a['iq'] - e['iq']
        for k, freq in enumerate(a['f_GHz']):
            peak = np.argmax(np.linalg.norm(change[k], axis=1))
            den = np.linalg.norm(scatter[k])
            if not den:
                raise ValueError(f'Zero reference for {path} at {freq}')
            db = 20 * np.log10(max(1e-30, np.linalg.norm(change[k]) / den))
            rows.append([int(a['tx']), str(a['pol']), round(freq, 6), db,
                         int(a['rx'][peak]), all(d['decay'] for d in cases), n, *lengths])
    print(f'{len(times)}/128 complete triplets')
    if not times:
        return
    with (root / 'overnight_matched.csv').open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['tx', 'pol', 'GHz', 'change_vs_scatter_dB', 'peak_rx', 'all_decay_logged', 'common_samples', 'torso_samples', 'insert_samples', 'empty_samples'])
        writer.writerows(rows)
    print(f'{len(rows)} rows in overnight_matched.csv, median change vs scatter {np.median([r[3] for r in rows]):.2f} dB')
    print(f'Approximate remaining solver hours {(128-len(times))*np.mean(times)/3600:.2f}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', nargs='?', type=Path, default=Path(__file__).resolve().parent)
    summarize(parser.parse_args().root)
