"""Collect complete or partial openEMS columns without rerunning the simulation."""
from pathlib import Path
import numpy as np
import argparse,csv,json,re

def collect(root,band):
    dirs=sorted(root.glob(band+'_*_torso/field.npz'))
    if not dirs:return
    logs=[]
    empty=False
    for num,src in enumerate(dirs):
        z=np.load(src)
        tx,pol=int(z['tx']),str(z['pol'])
        pi='HV'.index(pol)
        r=z['rx']
        f=z['f_GHz']
        iq=z['iq']
        assert np.array_equal(r,np.delete(np.arange(256),tx))
        assert iq.shape==(len(f),255,2) and np.isfinite(iq).all() and np.max(abs(iq))>0
        if num==0:
            data=np.full((len(f),256,2,256,2),np.nan+1j*np.nan,dtype='F')
            base=np.full_like(data,np.nan)
        data[:,tx,pi][:,r]=iq
        ref=src.parent.with_name(src.parent.name.replace('_torso','_empty'))/'field.npz'
        change=None
        if ref.exists():
            d=np.load(ref)
            assert np.array_equal(d['rx'],r) and np.allclose(d['nodes_mm'],z['nodes_mm'])
            base[:,tx,pi][:,r]=d['iq']
            change=np.linalg.norm(iq-d['iq'])/np.linalg.norm(d['iq'])
            assert change>1e-6
            empty=True
        text=(src.parent/'run.log').read_text(errors='replace')
        speed=re.findall(r'Speed:\s*([\d.]+) MCells/s',text)
        logs.append([tx,pol,float(z['elapsed']),speed[-1] if speed else None,'end-criteria of' in text and 'was reached before' not in text,change])
    print(band,len(logs),'columns',logs[:4])
    np.savez_compressed(root/(band+'_matrix.npz'),f_GHz=f,loaded=data,empty=base,nodes_mm=z['nodes_mm'])
    with open(root/(band+'_timing.csv'),'w') as stream:
        writer=csv.writer(stream)
        writer.writerow(['tx','pol','wall_s','MC_per_s','energy_reached','relative_field_change'])
        writer.writerows(logs)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('root',type=Path,nargs='?',default=Path('runs'))
    args=ap.parse_args()
    for band in ['low','high']:collect(args.root,band)
