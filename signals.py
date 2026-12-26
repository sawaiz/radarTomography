"""Generate full scans, raw synthetic switch voltages, and reconstruction checks."""
import argparse
import csv
import json
import platform
from pathlib import Path
import h5py
import numpy as np
from RingLab.hardware.VNA32 import calibration
from ring import C, F, Z, PORTS, UP, NORMAL, SLANT, ROOT, ideal, background, beads, outgoing


def readout(h, raw, power):
    """Example 3-state mixer with known phasors and offsets. Central scan only.
    Synthetic two-tap monitor uses a voltage sum and difference, not a PCB model.
    """
    p = np.exp(-1j*np.deg2rad([0.,119.,242.]))*[1.,.96,1.02]
    offset = np.array([.03,-.01,.024])
    dc = .9
    scale = np.sqrt(power*50)  # 50 ohm RMS voltage, unity transfer to mixer
    max_error = 0.
    h['lo_phasors'] = p
    h['offset_V'] = offset
    h.attrs.update(dc_V=dc, pose_mm=0., gain=1.,
                   monitor='Synthetic Vplus = a+b, Vminus = a-b. No PCB calibration.')
    for schedule in ['Schedule','Reciprocal']:
        with (ROOT/'RingLab'/'hardware'/'VNA32'/(schedule+'.csv')).open() as src:
            slots = list(csv.DictReader(src))
        group = h.create_group(schedule)
        group['tx_1based'] = np.array([int(r['TX']) for r in slots])
        names = [[r[f'ADC{i}'] for i in range(4)] for r in slots]
        group['labels'] = np.array(names, dtype='S12')
        for field in ('S_empty','S_loaded'):
            s = raw[field][len(Z)//2]
            v = np.full((len(F),len(slots),4),np.nan+1j*np.nan,complex)
            for j,row in enumerate(slots):
                tx = int(row['TX'])-1
                for i,key in enumerate(names[j]):
                    if key.startswith('J'):
                        v[:,j,i] = scale*s[:,int(key[1:])-1,tx]
                    elif key.startswith('SAMPLE'):
                        v[:,j,i] = scale*(1+(-1)**int(key[-1])*s[:,tx,tx])
                    elif key:
                        raise ValueError(key)
            adc = dc+offset+(v[...,None]*p.conj()).real
            group.create_dataset(field[2:]+'_V', data=adc, compression='gzip',shuffle=True)
            recovered = np.linalg.solve(calibration.basis(p), (adc-offset).reshape(-1,3).T)
            demod = (recovered[1]+1j*recovered[2]).reshape(v.shape)
            test = np.full_like(s,np.nan)
            for j,row in enumerate(slots):
                tx = int(row['TX'])-1
                for i,key in enumerate(names[j]):
                    if key.startswith('J'):
                        rx = int(key[1:])-1
                        if rx//8 != i:
                            raise ValueError('Incorrect bank')
                        test[:,rx,tx] = demod[:,j,i]/scale
                        if schedule=='Reciprocal':
                            test[:,tx,rx] = test[:,rx,tx]
                    if key == 'SAMPLE0':
                        v1, v2 = demod[:,j,i], demod[:,j,names[j].index('SAMPLE1')]
                        test[:,tx,tx] = (v1-v2)/(v1+v2)
            np.testing.assert_allclose(test,s,atol=1e-12,rtol=0.)
            max_error = max(max_error,float(np.max(abs(test-s))))
    return max_error


def simulate(config, out):
    cfg = json.loads(config.read_text())
    points = np.array(cfg['centers_mm'])
    power = cfg['incident_power_W']
    eps = np.array(cfg['relative_permittivity'])*(1-1j*np.array(cfg['loss_tangent']))
    k = 2*np.pi*F/C
    base = background(k)
    a = np.eye(32)*np.sqrt(power)
    stats = {'host':platform.node(),'shape':[len(Z),len(F),32,32],
             'empty_sigma_max':np.linalg.svdvals(base).max().item()}
    max_recip = max_sigma = 0.
    with h5py.File(out/'scan.h5','w') as f:
        f.attrs.update(order='pose,frequency,rx,tx', convention='exp(+jwt)',
                       reference_ohm=50., reference_plane='ideal matched dipole terminals',
                       connector='unity through to virtual VNA, no cable',
                       calibration_id='synthetic-unity-v1', host=platform.node(),
                       config=config.read_text(), model='short dipoles + coupled small dielectric spheres')
        f['frequency_Hz'],f['height_mm'] = F,Z
        f['centers_mm'] = PORTS[None]+Z[:,None,None]*UP
        f['inward'], f['electric_axis'] = NORMAL, SLANT
        f['a_sqrtW'] = a
        opts = dict(shape=(len(Z),len(F),32,32), chunks=(1,9,32,32),
                    compression='gzip',compression_opts=2,shuffle=True)
        for key in ('ideal_delta','S_empty','S_loaded','delta','b_empty_sqrtW','b_loaded_sqrtW'):
            f.create_dataset(key,dtype='complex128',**opts)
        f.create_dataset('valid',dtype=bool,**opts)
        for i,z in enumerate(Z):
            delta = beads(points,cfg['radii_mm'],eps,z,k)
            loaded = base+delta
            f['ideal_delta'][i] = ideal(points,cfg['ideal_weights'],z)
            f['S_empty'][i], f['S_loaded'][i], f['delta'][i] = base,loaded,delta
            f['b_empty_sqrtW'][i], f['b_loaded_sqrtW'][i] = base @ a,loaded @ a
            f['valid'][i] = np.isfinite(loaded) & np.isfinite(base)
            max_recip = max(max_recip,np.max(abs(loaded-loaded.swapaxes(-1,-2))))
            max_sigma = max(max_sigma,np.linalg.svdvals(loaded).max())
            if z == 0:
                simple = beads(points,cfg['radii_mm'],eps,z,k,coupled=False)
                stats['coupling_fraction'] = float(np.linalg.norm(simple-delta)/np.linalg.norm(delta))
                stats['central_rms_delta_dB'] = float(10*np.log10(np.mean(abs(delta)**2)))
                stats['central_rms_direct_dB'] = float(10*np.log10(np.mean(abs(base)**2)))
                stats['central_max_delta_dB'] = float(20*np.log10(abs(delta).max()))
                g = np.full(32,.1j)
                b = outgoing(loaded,a[:,0],g)
                np.testing.assert_allclose(b, outgoing(loaded,a[:,0]+g*b),atol=1e-14)
        stats['loaded_sigma_max'] = float(max_sigma)
        stats['reciprocity_max'] = float(max_recip)
        if max_recip > 1e-12 or not np.isfinite(max_sigma):
            raise ValueError('Invalid network')
        stats['readout_max_error'] = readout(f.create_group('three_phase'),f,power)
        err = np.max(abs(f['ideal_delta'][len(Z)//2]-np.load(ROOT/'RingLab'/'ideal_delta.npz')['delta']))
        stats['reference_error'] = float(err)
    print(stats)
    (out/'scan.json').write_text(json.dumps(stats,indent=2))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--config',type=Path, default=ROOT/'targets.json')
    ap.add_argument('--out',type=Path,default=ROOT/'results')
    args = ap.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    simulate(args.config,args.out)
