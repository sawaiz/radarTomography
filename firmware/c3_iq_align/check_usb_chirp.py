"""Offline correlation screen for the 80 us shielded USB experiment."""
import argparse
import json
import zlib
import numpy as np
from pathlib import Path
from scipy.signal import fftconvolve,resample_poly
from capture_c3_iqalign import decode_words
from iqtx import encode, crc


def search(x, ref):
    """Normalized correlation amplitude. Search the entire recording."""
    x = x - x.mean()
    n = len(ref)
    energy = np.r_[0,np.cumsum(abs(x)**2)]
    norm = np.sqrt(np.maximum(1,energy[n:]-energy[:-n])*np.vdot(ref,ref).real)
    best = (-1,None,None)
    for hz in range(-200000,200001,5000):
        model = ref*np.exp(2j*np.pi*hz*np.arange(n)/16e6)
        score = abs(fftconvolve(x,model[::-1].conj(),mode='valid'))/norm
        i = int(score.argmax())
        best = max(best,(float(score[i]),i/16,hz))
    return dict(amplitude=round(best[0],5),lag_us=best[1],offset_hz=best[2])


def check(path):
    meta=json.loads((path/'report.json').read_text())
    ref=json.loads((path/'reference.json').read_text())
    rate,words=encode(ref,meta['peak'])
    if rate not in (40,80) or len(words)!=80*rate or crc(words)!=meta['crc'] or meta['rate_msps']!=16:
        raise ValueError('Wrong reference or CRC')
    iq=decode_words(np.asarray(words,dtype='<u4'))
    # TX has positive Q in the high field, RX uses negative Q.
    tx=iq[:,0]-1j*iq[:,1]
    result=dict(tx=meta['tx'],receivers=[])
    for k in ('rx0','rx1'):
        wire=(path/(k+'.raw')).read_bytes()
        if len(wire)!=65520 or zlib.crc32(wire)!=int(meta[k]['crc32'],16):
            raise ValueError('Bad capture')
        raw=np.frombuffer(wire,'<u4')
        z=decode_words(raw)
        x=z[:,0]+1j*z[:,1]
        r=dict(peak=int(abs(z).max()),gain=np.unique(raw>>20&255).tolist())
        for label,up,down in [('nominal',2,5),('twice_duration',4,5),('half_duration',1,5)]:
            model=resample_poly(tx,up,down*(rate//40))
            r[label]=search(x,model)
            r[label+'_conjugate']=search(x,model.conj())
        result['receivers'].append(r)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('control',type=Path)
    p.add_argument('shot',type=Path)
    args=p.parse_args()
    print(json.dumps(dict(control=check(args.control),shot=check(args.shot)),indent=2))
