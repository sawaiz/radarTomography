"""Summarize complete overnight triplets, including while the queue runs."""
import argparse
import csv
import re
from pathlib import Path
import numpy as np


def read_case(path):
    with np.load(path / 'field.npz') as data:
        case = {k: data[k] for k in ('tx', 'rx', 'pol', 'f_GHz', 'nodes_mm', 'iq', 'elapsed')}
    if case['iq'].shape != (13, 255, 2) or not np.isfinite(case['iq']).all():
        raise ValueError(f'Invalid spectrum in {path}')
    log = (path / 'run.log').read_text(errors='replace').lower()
    energy = re.findall(r'energy:.*?\(\s*(-\s*[0-9.]+)\s*db\)', log)
    case['decay'] = bool(energy and float(energy[-1].replace(' ', '')) <= -30)
    return case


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
                         int(a['rx'][peak]), all(d['decay'] for d in cases)])
    print(f'{len(times)}/128 complete triplets')
    if not times:
        return
    with (root / 'overnight.csv').open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['tx', 'pol', 'GHz', 'change_vs_scatter_dB', 'peak_rx', 'all_decay_logged'])
        writer.writerows(rows)
    print(f'{len(rows)} rows in overnight.csv, median change vs scatter {np.median([r[3] for r in rows]):.2f} dB')
    print(f'Approximate remaining solver hours {(128-len(times))*np.mean(times)/3600:.2f}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', nargs='?', type=Path, default=Path(__file__).resolve().parent)
    summarize(parser.parse_args().root)
