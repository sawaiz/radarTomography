"""Generate offline all-link browser. Level/phase are quantized only in this preview."""
import numpy as np
from .focus_links import dest,freqs
import base64,json
from pathlib import Path
if __name__=='__main__':
    data={}
    for key in ['arm16','arm32','torso32']:
        z=np.load(dest/(key+'.npz'))
        y=z['received']
        ref=np.linalg.norm(z['empty'].reshape(12,-1),axis=1)/np.sqrt(4*z['rx_mask'].sum())
        mag=20*np.log10(abs(y)/ref[:,None,None,None,None]+1e-12)
        val=np.rint((np.clip(mag,-80,22)+80)*2.5).astype('B')
        phi=np.rint((np.angle(y)+np.pi)*255/(2*np.pi)).astype('B')
        data[key]=base64.b64encode(np.stack([val,phi],axis=-1)).decode()
    (dest/'explore.html').write_text(Path(__file__).with_name('focus_links.html').read_text().replace('MATRICES',json.dumps(data)))
