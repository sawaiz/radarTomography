"""Private 16 MS/s clock and background IQ profiles from fixed-role turns."""
import argparse
import json
from pathlib import Path
import numpy as np
from pair_phase import analyze
from rotate_iq import decode_words

RATE = 16
SIZE = 80 * RATE


def profiles(root):
    for run in ('fixed0','fixedRepeat'):
        for sender in '012':
            folder = root / run / sender
            cfg = json.loads((folder/'settings.json').read_text())
            if (cfg['rate_msps'],cfg['gain'],cfg['gap_us'],cfg['count']) != (16,44,0,16):
                raise ValueError(f'Unexpected capture configuration at {folder}')
            rows,_ = analyze(folder)  # checks all file lengths and CRCs
            meta = [json.loads((folder/f'{k}.json').read_text()) for k in 'BC']
            # Local timestamps have separate origins. Only the slope is meaningful.
            epochs = [[m[r['index']]['start_us']+r['starts'][j] for j,m in enumerate(meta)]
                      for r in rows]
            t = np.array([r['index'] for r in rows])*cfg['period_us']*1e-6
            ppm = np.polyfit(t,np.diff(epochs,axis=1).ravel(),1)[0]
            for r in rows:
                background, levels = [], []
                for key,start in zip('BC',r['starts']):
                    data = np.fromfile(folder/f"{r['index']:03}-{key}.raw",'<u4')
                    iq = decode_words(data)
                    x = iq[:,0]+1j*iq[:,1]
                    k = round(start*RATE)
                    # Preserve two distinct, contiguous background segments. Avoid preamble.
                    if k < 2*SIZE + 32*RATE:
                        raise ValueError('Insufficient background')
                    noise = x[:2*SIZE].reshape(2,SIZE)
                    noise = noise - noise.mean(axis=1,keepdims=True)
                    signal = x[k:k+SIZE]
                    levels.append(np.sqrt(max(1,signal.var()-noise.var())))
                    background.append(noise)
                yield dict(noise=background, rms=levels, ppm=ppm, cfo=r['cfo'],
                           gap=r['spacing_us'], innovation=r['long_deg'],
                           repeat=run=='fixedRepeat', sender=int(sender))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    rows = list(profiles(args.root))
    np.savez_compressed(args.output,**{k:np.array([r[k] for r in rows]) for k in rows[0]})
    print(len(rows),'accepted capture pairs')
