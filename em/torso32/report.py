"""Inspect the completed low-band one-transmitter native torso run at 2.44 GHz."""
from pathlib import Path
import numpy as np
import csv
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
dest=Path(__file__).resolve().parents[2]/'results'/'tomography'/'focus32'/'openems32'
def compare():
    loaded,empty=[dict(np.load(dest/f'{k}.npz')) for k in ('torso','empty')]
    rx=loaded['rx']
    assert np.array_equal(rx,empty['rx']) and len(rx)==255
    assert np.allclose(loaded['nodes_mm'],empty['nodes_mm'])
    assert np.allclose(loaded['f_GHz'],empty['f_GHz'])
    l=loaded['iq'];e=empty['iq']
    assert np.isfinite(l).all() and np.isfinite(e).all()
    assert np.count_nonzero(np.linalg.norm(l,axis=(0,2)))==255
    d=np.linalg.norm(l-e)/np.linalg.norm(e)
    print('Relative change all',d,'timings',loaded['elapsed'],empty['elapsed'])
    assert d>1e-5
    mag=lambda v:np.linalg.norm(v,axis=-1)
    ref=np.sqrt(np.mean(mag(e[2])**2))
    db=lambda v:20*np.log10(np.maximum(v/ref,1e-12))
    fields={}
    for name,a in [('empty',e),('loaded',l),('difference',l-e)]:
        m=np.full(256,np.nan)
        m[rx]=db(mag(a[2]))
        fields[name]=[float(x) for x in np.nanpercentile(m,[0,50,100])]
    summary={
        'status':'native low-band one-transmitter torso check; all other TX columns pending',
        'frequency_GHz':float(loaded['f_GHz'][2]),
        'tx_device':int(loaded['tx']),
        'tx_polarization':str(loaded['pol']),
        'receivers':int(len(rx)),
        'source_model':'ideal H-polarized electric-field box; not an A16 tile, PCB, ground, switch or matching network',
        'relative_complex_field_change':float(d),
        'field_db_relative_to_empty_rms_min_median_max':fields,
        'elapsed_s':{'loaded':float(loaded['elapsed']),'empty':float(empty['elapsed'])},
        'runtime_convergence':{
            'loaded_steps':616,'empty_steps':632,
            'loaded_final_energy_dB':-34.52,'empty_final_energy_dB':-35.75,
            'end_criteria_dB':-30,
        },
        'high_band_timing_run':{
            'status':'not valid as a field/imaging result',
            'reason':'capped at 256 steps; excitation cut from 496 to 256 steps; the last logged energy was about -6 dB at step 248; no empty reference',
            'elapsed_s':662.2087171999738,
            'solver_s':82.93,
            'operator_build_s':579.28,
            'cells':15463539,
            'speed_MCells_s':47.73,
        },
        'notes':[
            'Only one of 256 transmitter columns has been simulated.',
            'The source is an ideal field box, so this is not a full-wave A16 antenna-pattern validation.',
            'The high-band run is a timing sample only and must be rerun for at least the full pulse and decay before field use.',
        ],
    }
    (dest/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    with open(dest/'readings.csv','w') as file:
        w=csv.writer(file)
        w.writerow(['GHz','device','row','slot','loaded_H_re','loaded_H_im','loaded_V_re','loaded_V_im','empty_H_re','empty_H_im','empty_V_re','empty_V_im','loaded_db','empty_db','difference_field_db'])
        for k,f in enumerate(loaded['f_GHz']):
            for j,r in enumerate(rx):
                w.writerow([f,r,r//32,r%32,*np.column_stack([np.r_[l[k,j],e[k,j]].real,np.r_[l[k,j],e[k,j]].imag]).ravel(),db(mag(l[k,j])),db(mag(e[k,j])),db(mag(l[k,j]-e[k,j]))])
    dark='#0b1827';white='#edf5ff';gray='#aac4dc'
    fig,axs=plt.subplots(3,1,figsize=(12,8.9),facecolor=dark)
    fig.subplots_adjust(top=.815,bottom=.15,left=.088,right=.89,hspace=.50)
    fig.text(.08,.923,'32 × 8   /   openEMS one-transmitter torso check',color=white,weight='bold',fontsize=22)
    fig.text(.08,.879,'2.44 GHz    •    H-polarized ideal field source at device 128    •    Combined |H,V| receiver field    •    255 receivers',color=gray,fontsize=11.5)
    for ax,a,title in zip(axs,[e,l,l-e],['Empty bore','Thorax','Complex difference   | loaded − empty |']):
        m=np.full(256,np.nan)
        m[rx]=db(mag(a[2]))
        print(title,'min median max',np.round(np.nanpercentile(m,[0,50,100]),2),'opposite',m[144])
        image=ax.imshow(m.reshape(8,32),origin='lower',cmap='inferno',vmin=-40,vmax=12,aspect='auto')
        ax.set_facecolor('#76dfde')
        ax.set_title(title,loc='left',color=white,fontsize=12)
        ax.tick_params(colors=gray,labelsize=9)
        ax.set_ylabel('Row',color=gray)
        ax.set_xticks(range(0,32,2));ax.set_yticks(range(0,8,2))
    cb=fig.colorbar(image,cax=fig.add_axes([.914,.13,.015,.70]))
    cb.ax.tick_params(colors=white);cb.set_label('dB relative to empty RMS',color=white)
    fig.text(.48,.094,'Angular position in row',ha='center',color=gray)
    fig.text(.08,.052,'Cyan marks the active source. Columns 0 and 31 are adjacent; column 16 is opposite. Odd rows have a half-slot offset.',color=gray)
    fig.text(.08,.025,'This is a torso-only native check with an ideal field source, not an A16 antenna or PCB simulation.',color=gray)
    fig.savefig(dest/'receivers.png',dpi=140)
if __name__=='__main__':compare()
