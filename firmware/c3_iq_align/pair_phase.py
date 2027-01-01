"""Measure two-pilot receiver phase prediction, without fitting to pilot two."""
import argparse
from collections import Counter
import json
from pathlib import Path
import zlib

import numpy as np
from rotate_iq import estimate, payload_match, decode_words, N
from reference_radar import align, packet_pair


def wrap(angle):
    return float((angle+180)%360-180)


def long_fit(raw, first):
    """Fit the first 80 us in ten blocks and predict phase at pilot two."""
    signals = []
    t = np.arange(80*16)/16
    for w,f in zip(raw,first):
        iq = decode_words(w)
        x = iq[:,0]+1j*iq[:,1]
        q = f['ltf_sample'] + t*16
        y = np.interp(q,np.arange(N),x-x.mean())
        signals.append(y*np.exp(-2j*np.pi*f['cfo_hz']*t/1e6))
    for signal in signals:
        energies = np.sum(abs(signal.reshape(10,128))**2,axis=1)
        if min(energies) < .1*max(energies):
            raise ValueError('incomplete first pilot')
    cross = (signals[0].conj()*signals[1]).reshape(10,128)
    centers = np.arange(4,80,8)-.5/16
    phasors = cross.sum(axis=1)
    slope,offset = np.polyfit(centers,np.unwrap(np.angle(phasors)),1)
    return np.rad2deg(offset),np.rad2deg(slope)


def measure(raw):
    fits = [estimate(w,16,pair=True) for w in raw]
    first, second = zip(*fits)
    matches = [payload_match(raw,p) for p in (first,second)]
    if min(matches) < .35:
        raise ValueError('payload disagreement')
    dt = np.array([b['ltf_us']-a['ltf_us'] for a,b in fits])
    if abs(dt[0]-dt[1]) > .15:
        raise ValueError('inconsistent pilot spacing')
    def phase(p):
        return wrap(p[1]['phase_deg']-p[0]['phase_deg'])
    delta = wrap(phase(second)-phase(first))
    drift = np.diff([f['cfo_hz']*t for f,t in zip(first,dt)])[0]*.00036
    a,b = [align(w,f,0) for w,f in zip(raw,first)]
    train = packet_pair(a[208:],b[208:],16,(a[:128],b[:128]))
    correction = train['residual_cfo_hz']*dt.mean()*.00036
    offset, slope = long_fit(raw,first)
    prediction = offset+slope*dt.mean()
    return dict(long_deg=wrap(phase(second)-drift-prediction),
                first_deg=phase(first), second_deg=phase(second), spacing_us=float(dt.mean()),
                offset_deg=offset, slope_deg_us=slope,
                starts=[f['ltf_us'] for f in first], cfo=[f['cfo_hz'] for f in first],
                min_match=min(matches), raw_deg=delta, ltf_deg=wrap(delta-drift),
                corrected_deg=wrap(delta-drift-correction),
                intra_deg=train['corrected_error_deg'])


def analyze(folder):
    config = json.loads((folder/'settings.json').read_text())
    records = [json.loads((folder/f'{k}.json').read_text()) for k in 'ABC']
    if any(len(r)!=config['count'] for r in records):
        raise ValueError('Incomplete series')
    rows = []
    errors = Counter()
    for i in range(config['count']):
        raw = []
        for k,r in zip('BC',records[1:]):
            data = (folder/f'{i:03}-{k}.raw').read_bytes()
            if len(data)!=4*N or zlib.crc32(data)!=int(r[i]['crc32'],16):
                raise ValueError('Bad IQ record')
            raw.append(np.frombuffer(data,'<u4'))
        try:
            rows.append(dict(index=i,**measure(raw)))
        except ValueError as exc:
            errors[str(exc)] += 1
    # Negative control: preserve prediction, substitute the next accepted
    # observation within this same role assignment, wrapping at series end.
    if len(rows) > 1:
        for cur,other in zip(rows,rows[1:]+rows[:1]):
            cur['shifted_deg'] = wrap(cur['long_deg']-cur['second_deg']+other['second_deg'])
    for prev,cur in zip(rows,rows[1:]):
        if cur['index'] != prev['index']+1:
            continue
        dt = np.array([r[cur['index']]['start_us'] - r[prev['index']]['start_us']
                       for r in records[1:]]) + np.subtract(cur['starts'],prev['starts'])
        drift = np.diff(np.multiply(prev['cfo'],dt))[0]*.00036
        cur['between_deg'] = wrap(cur['first_deg'] - prev['first_deg'])
        cur['extrapolated_deg'] = wrap(cur['first_deg'] - prev['offset_deg']
                                       - drift - prev['slope_deg_us']*dt.mean())
    return rows,errors


def summary(rows):
    if not rows:
        return dict(valid=0)
    result = dict(valid=len(rows))
    for k in ['spacing_us','min_match','raw_deg','ltf_deg','corrected_deg','long_deg','intra_deg']:
        result[k] = round(float(np.median([abs(r[k]) for r in rows])),3)
    for key in ('between_deg','extrapolated_deg','shifted_deg'):
        values = [abs(r[key]) for r in rows if key in r]
        if values:
            result[key] = round(float(np.median(values)),3)
    result['adjacent'] = sum('between_deg' in r for r in rows)
    result['long_p90_deg'] = round(float(np.percentile([abs(r['long_deg']) for r in rows],90)),3)
    result['first_R'] = round(float(abs(np.mean(np.exp(1j*np.deg2rad([r['first_deg'] for r in rows]))))),3)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folders',type=Path,nargs='+')
    parser.add_argument('--save',type=Path)
    args = parser.parse_args()
    output = []
    pooled = []
    for path in args.folders:
        rows,errors = analyze(path)
        pooled.extend(rows)
        print(path,summary(rows),dict(errors))
        output.append(dict(series=path.name,summary=summary(rows),rejected=errors,turns=rows))
    if len(output) > 1:
        combined = summary(pooled)
        combined.pop('first_R',None)  # Different receiver pairs have different offsets.
        print('pooled',combined)
    if args.save:
        args.save.write_text(json.dumps(output,indent=2,allow_nan=False)+'\n')
