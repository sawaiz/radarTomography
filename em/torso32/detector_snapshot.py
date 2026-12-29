"""From the Chimera run folder, extract a compact snapshot without waveforms."""
from pathlib import Path
import numpy as np
from analyze_overnight import read_case

def snapshot(root):
    keys, data = [], []
    for directory in sorted((root/'runs').glob('low_*_torso')):
        paths = [directory.with_name(directory.name[:-5]+s) for s in ('empty','torso','insert')]
        if not all((p/'field.npz').exists() for p in paths):
            continue
        cases = list(map(read_case, paths))
        if not all(c['decay'] for c in cases):
            continue
        a = cases[0]
        if not data:
            nodes, freq = a['nodes_mm'], a['f_GHz']
        for c in cases:
            assert np.array_equal(c['nodes_mm'], nodes) and np.array_equal(c['f_GHz'], freq)
            assert np.array_equal(c['rx'], np.delete(np.arange(256),int(a['tx'])))
            assert c['tx']==a['tx'] and c['pol']==a['pol']
        keys.append((str(int(a['tx'])), str(a['pol'])))
        # Store complex differences before any precision reduction.
        e,t,i = [c['iq'] for c in cases]
        data.append(np.stack([e,t-e,i-t]))
    if not data:
        raise ValueError('No complete sets with confirmed decay')
    np.savez_compressed(root/'detector_snapshot.npz',keys=keys,nodes=nodes,
                        freq=freq,fields=np.asarray(data,dtype='complex64'))
    print(len(data),'sets exported',freq)

if __name__=='__main__':
    snapshot(Path.cwd())
