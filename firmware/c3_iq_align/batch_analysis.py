"""Aggregate independent batches without constructing transitions between sessions."""
from pathlib import Path
import argparse
import json
import numpy as np
from pilot_analysis import analyze, wrap, position_budget
from plot_usb_iq import signal


def median_abs(values):
    return float(np.median(np.abs(values)))


def combine(runs):
    rows = [r for run in runs for r in run['records']]
    summaries = [run['summary'] for run in runs]
    elapsed = sum(s['duration_s'] for s in summaries)
    errors = []
    for run in runs:
        good = [r for r in run['records'] if r['accepted']]
        bias = run['summary']['prediction']['bias_deg']
        errors.extend(wrap(r['error_deg']-bias) for r in good[8:])
    e = np.array(errors)
    result = dict(total=len(rows),accepted=sum(r['accepted'] for r in rows),
                  transitions=sum('gap_s' in r for r in rows),duration_s=elapsed,
                  rate_hz=len(rows)/elapsed,accepted_hz=sum(r['accepted'] for r in rows)/elapsed,
                  upload_ms=sum(s['upload_per_shot_ms']*s['total'] for s in summaries)/len(rows),
                  test_count=len(e),median_deg=median_abs(e),rms_deg=float(np.sqrt(np.mean(e**2))),
                  p90_deg=float(np.percentile(abs(e),90)),position=position_budget(e))
    for key in ('gap_s','change_pair_deg','predicted_deg','change_aligned_deg','spectral_change_deg'):
        result[key] = median_abs([r[key] for r in rows if key in r])
    return result


def control_check(root):
    powers = []
    for p in sorted(root.glob('*/report.json')):
        meta = json.loads(p.read_text())
        if meta['tx']!='disarmed':
            raise ValueError('Expected disarmed control')
        for key in ('rx0','rx1'):
            signal(p.parent,key,samples=2048)
            powers.append(meta[key]['power'])
    return dict(control_windows=len(powers),maximum_power=max(powers))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('control',type=Path)
    p.add_argument('runs',type=Path,nargs='+')
    args = p.parse_args()
    runs = [analyze(root) for root in args.runs]
    print(json.dumps(dict(summary=combine(runs),control=control_check(args.control),runs=runs),
                     indent=2, allow_nan=False))
