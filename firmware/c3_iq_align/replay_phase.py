"""Reprocess complete three-C3 rotation folders without touching the captures."""
import argparse
from collections import Counter
import json
from pathlib import Path
import zlib

import numpy as np

from reference_radar import packet_report
from rotate_iq import N, estimate, payload_match


def replay(folder):
    session = json.loads((folder/'session.json').read_text())
    rate = session['rate_msps']
    slots = session['slots']
    if not session['complete'] or len(session['boards']) != 3 or not slots:
        raise ValueError('Expected a complete three-board rotation')
    pairs = []
    errors = Counter()
    count = 0
    for i, slot in enumerate(slots):
        tx = 'ABC'[i % 3]
        rx = [k for k in 'ABC' if k != tx]
        if slot['tx'] != tx or slot['rx'] != rx:
            raise ValueError(f'Unexpected rotation at turn {i}')
        raw = []
        for k in rx:
            data = (folder/f'{i//3:03}-{tx}'/f'{k}.raw').read_bytes()
            if len(data) != 4*N or zlib.crc32(data) != int(slot['captures'][k]['crc32'], 16):
                raise ValueError(f'Bad capture at turn {i} on {k}')
            raw.append(np.frombuffer(data, dtype='<u4'))
            count += 1
        if not slot['ok']:
            errors[slot['error']] += 1
            continue
        fits = [estimate(w, rate) for w in raw]
        if payload_match(raw, fits) < .35:
            raise ValueError(f'Previously accepted payload failed replay at turn {i}')
        slot['reference_pairs'] = packet_report(rx, raw, fits, rate)
        pairs.append(slot['reference_pairs'][''.join(rx)])
    def median(key, absolute=False):
        values = [p[key] for p in pairs]
        return round(float(np.median(np.abs(values) if absolute else values)), 3)
    if not pairs:
        raise ValueError('No valid paired captures')
    report = dict(gain=session['gain'], rate_msps=rate, window_us=N/rate,
                  turns=len(slots), crc_checked=count, valid=len(pairs), rejected=dict(errors),
                  phase_median_abs_deg=[median(k, True) for k in ('scalar_error_deg','corrected_error_deg')],
                  suppression_median_db=[median(k) for k in ('scalar_suppression_db','suppression_db')],
                  improved=sum(abs(p['corrected_error_deg']) < abs(p['scalar_error_deg']) for p in pairs))
    return session, report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folders', type=Path, nargs='+')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    reports = []
    for folder in args.folders:
        session, report = replay(folder)
        reports.append(report)
        with (args.output/f'{folder.name}.json').open('x') as out:
            json.dump(session, out, allow_nan=False)
    print(json.dumps(reports, indent=2, allow_nan=False))
