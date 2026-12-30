"""Estimate relative installed response from four-board rotation captures."""
import json,csv,argparse
from pathlib import Path
import numpy as np

def measure(root,dut,step):
    peers=[k for k in 'ABCD' if k!=dut]
    rows={}
    signature=None
    for angle in range(0,360,step):
        report=json.loads((root/f'{angle:03d}'/'session.json').read_text())
        key=[report[k] for k in ('boards','gain','rate_msps','center_mhz')]
        if signature is None:signature=key
        if key!=signature or set(key[0])!=set('ABCD') or not report['complete']:
            raise ValueError(f'Inconsistent or incomplete session at {angle}')
        for slot in report['slots']:
            if not slot['ok']:continue
            tx=slot['tx']
            mag={k:20*np.log10(v['magnitude_adc']) for k,v in slot['captures'].items()}
            if len(mag)!=3 or not np.isfinite(list(mag.values())).all():
                raise ValueError('Missing or invalid receiver')
            for j,k in enumerate(peers):
                bearing=(120*j-angle)%360
                if tx==k:
                    # Remove common transmitter changes using both fixed stations.
                    z=mag[dut]-np.mean([mag[p] for p in peers if p!=k])
                    rows.setdefault(('rx',k,bearing),[]).append(z)
                if tx==dut:rows.setdefault(('tx',k,bearing),[]).append(mag[k])
    table=[]
    for mode in ('rx','tx'):
        y=np.array([[np.median(rows[(mode,k,a)]) if len(rows.get((mode,k,a),()))>=3 else np.nan
                     for a in range(0,360,step)] for k in peers])
        if not np.isfinite(y).all():raise ValueError('Require at least three valid turns per board per angle')
        y-=np.median(y,axis=1,keepdims=True)
        curve=np.median(y,axis=0)
        for i,a in enumerate(range(0,360,step)):
            table.append([dut,mode,a,curve[i]-curve.max(),np.ptp(y[:,i]),min(len(rows[(mode,k,a)]) for k in peers)])
    return table

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--dut',choices=list('ABCD'),default='A')
    p.add_argument('--step',choices=[5,10,15,20,30,40,60],type=int,default=15)
    a=p.parse_args()
    table=measure(a.folder,a.dut,a.step)
    with (a.folder/'pattern.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['board','direction','bearing_deg','relative_dB','station_range_dB','min_turns'])
        w.writerows(table)
