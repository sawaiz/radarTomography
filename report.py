"""Rebuild engineering figures and numerical checks from Chimera outputs."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from ring import F
out=Path('results')
def db(x):return 20*np.log10(np.maximum(abs(x),1e-12))
def style(ax):
    ax.spines[['top','right','bottom','left']].set_visible(False)
    ax.grid(color='#d7e1e6',alpha=.7)
    ax.tick_params(length=0,pad=6)
    ax.set_axisbelow(True)
def title(ax,s):
    style(ax)
    ax.set_title(s,loc='left',pad=14,fontsize=14,weight='bold')
ink='#14344b';teal='#008577';orange='#cc5424';blue='#427eaf'
plt.rcParams.update({'text.color':ink,'axes.labelcolor':ink,'xtick.color':ink,'ytick.color':ink,'legend.frameon':False,'font.size':10,'lines.linewidth':2.2})
fig,axes=plt.subplots(2,2,figsize=(12.8,9.3))
fig.subplots_adjust(left=.085,right=.97,bottom=.115,top=.815,wspace=.25,hspace=.48)
fig.text(.065,.935,'RingLab   /   What can the 800 mm ring resolve?',size=21,weight='bold')
fig.text(.065,.885,'32 boards   •   4 disks per board   •   61.4 mm pitch   •   31 positions over 600 mm of vertical travel',size=12)
p=np.load(out/'aperture.npz')
u=p['u_mm']
ax=axes[0,0]
title(ax,'One point at the center')
for key,color,label in [('1_0_2',orange,'Fixed z   136 mm'),('31_0_2',teal,'Scanned z   40 mm'),('31_0_0',ink,'Scanned x   35 mm')]:
    ax.plot(u,db(p[key][:,120]),label=label,color=color)
ax.set(xlabel='Offset from point (mm)',ylabel='Relative power (dB)',ylim=(-22,1),xlim=(-120,120))
ax.axhline(-3.01,color='#737e85',ls=':',lw=1);ax.legend(fontsize=9,loc='lower center',frameon=True,framealpha=.97)
ax=axes[0,1]
title(ax,'Two points along the vertical axis')
for sep,col in [(50,orange),(72,teal),(90,ink)]:
    g=p['31_0_2'];w=abs(g[:,120-sep//2]+g[:,120+sep//2])
    ax.plot(u,db(w/w.max()),color=col,label=f'{sep} mm')
ax.set(xlabel='Height relative to midpoint (mm)',ylabel='Relative power (dB)',ylim=(-15,.5),xlim=(-100,100))
ax.axhline(-3,color='#737e85',ls=':',lw=1);ax.legend(ncol=3,loc='lower center',fontsize=9,frameon=True,framealpha=.97)
ax=axes[1,0];title(ax,'Point width away from the scan center')
for file,shape,ls,label in [('aperture','o','-','Phase only'),('vector','s','--','Dipoles')]:
    rows=list(csv.DictReader((out/(file+'.csv')).open()))
    for axis,col in [('z',teal),('x',ink)]:
        data=[(int(r['target_z_mm']),float(r['width_mm'])) for r in rows if r['heights']=='31' and r['axis']==axis]
        ax.plot(*zip(*data),marker=shape,ls=ls,color=col,label=label+' / '+axis)
ax.set(xlabel='Axial distance from center (mm)',ylabel='Power FWHM (mm)',ylim=(20,125))
ax.legend(ncol=2,fontsize=9)
ax=axes[1,1];title(ax,'Antenna match depends on mesh and stackup')
records=[]
for folder,label,col in [('d33','33.3 mm • coarse',orange),('d32','32 mm • coarse',blue),('fine','32 mm • fine',teal),('jlc','32 mm • JLC trial',ink)]:
    path=Path('em')/folder/'column.npz'
    if not path.exists():continue
    data=np.load(path);f=data['f_Hz']/1e6
    s=db(data['S_rx'][:,0]);ix=(f>=2400)&(f<=2480)
    records.append([folder,f[s.argmin()],s.min(),s[342],s[ix].max(),db(data['S_rx'][342,1])])
    ax.plot(f,s,color=col,label=label)
ax.axvspan(2400,2480,color=teal,alpha=.09);ax.axhline(-10,color='#737e85',ls=':',lw=1)
ax.set(xlabel='Frequency (MHz)',ylabel='S11 (dB)',xlim=(2300,2580),ylim=(-25,0))
ax.legend(fontsize=9,ncol=2,loc='lower center',frameon=True,framealpha=.97)
fig.text(.065,.047,'Ideal coherent imaging in air. Two equal, in-phase points. The dipole check includes distance loss and polarization.',size=10)
fig.text(.065,.025,'Antenna curves are isolated, matched-load openEMS trials. These estimates do not establish material penetration or hardware performance.',size=10)
fig.savefig(out/'overview.png',dpi=150)
with (out/'antenna.csv').open('w',newline='') as h:
    writer=csv.writer(h);writer.writerow(['case','min_MHz','min_dB','S11_2442_dB','worst_in_band_dB','S21_2442_dB']);writer.writerows(records)
print(records)
with np.load(out/'c3_32_800.npz') as data:
    rx,tx=data['rx'],data['tx']
    assert len(set(zip(rx,tx)))==63488 and (rx//8!=tx//8).all()
    np.testing.assert_array_equal(data['f_Hz'],F)
    s=data['S_loaded'];base=data['S_empty'];delta=data['delta'];a=data['a_sqrtW']
    np.testing.assert_allclose(s-base,delta,atol=1e-15)
    np.testing.assert_allclose(s*a,data['b_loaded_sqrtW'])
    np.testing.assert_allclose(base*a,data['b_empty_sqrtW'])
    pair=np.flatnonzero((tx==0)&(rx==128))[0]
    t=np.arange(1001)*1e-11
    carrier=np.sqrt(2*50)*a*np.exp(2j*np.pi*F[42]*t)
    np.savetxt(out/'waveforms.csv',np.column_stack([t,carrier.real,(carrier*base[42,pair]).real,(carrier*s[42,pair]).real,(carrier*delta[42,pair]).real]),delimiter=',',header='seconds,incident_V,received_empty_V,received_loaded_V,received_difference_V',comments='')
    print('Sample link',db(base[42,pair]),db(delta[42,pair]))
    for x in [base,delta]:print('RMS',10*np.log10(np.mean(abs(x)**2)))
data=np.load('em/board/column.npz')
print('board dB',db(data['S_rx'][342]))
for i in [1,2]:
    a=np.load(f'em/empty{i}/column.npz');b=np.load(f'em/sphere{i}/column.npz')
    for axis in 'xyz':np.testing.assert_array_equal(a[axis+'_mm'],b[axis+'_mm'])
fig,axes=plt.subplots(2,1,figsize=(11,6.8))
fig.subplots_adjust(left=.1,bottom=.15,right=.96,top=.77,hspace=.65)
fig.text(.08,.92,'From antenna port to target echo',size=21,weight='bold')
fig.text(.08,.86,'Continuous-wave example   /   2.442 GHz   /   0 dBm into 50 Ω   /   board 1 to 17, bottom horizontal feeds',size=11)
ax=axes[0];title(ax,'One link at the antenna terminals')
ax.plot(t*1e9,carrier.real*1e3,label='Incident (mV)',color=ink)
ax.plot(t*1e9,(carrier*s[42,pair]).real*1e3,label='Received (mV)',color=teal)
ax.set(xlim=(0,2.1),ylabel='Voltage (mV)',xlabel='Time (ns)')
ax.legend(loc='upper right',frameon=True)
ax=axes[1];title(ax,'Loaded minus empty after complex subtraction')
ax.plot(t*1e9,(carrier*delta[42,pair]).real*1e6,color=orange,label='Scattered (µV)')
ax.set(xlim=(0,2.1),ylabel='Voltage (µV)',xlabel='Time (ns)')
ax.legend(loc='upper right',frameon=True)
fig.text(.1,.04,'Simulated matched short dipoles and two weak dielectric beads in free space. Voltage scales differ by 1,000×.',size=10)
fig.savefig(out/'signals.png',dpi=145)
# Keep the raw incident and received pulse times from openEMS, unchanged.
traces=[np.loadtxt(f'em/board/port_ut_{i}',comments='%') for i in range(1,9)]
for tr in traces:np.testing.assert_equal(tr[:,0],traces[0][:,0])
np.savetxt(out/'board_voltage.csv',np.column_stack([traces[0][:,0]]+[tr[:,1] for tr in traces]),
           delimiter=',',header='seconds,'+','.join('port%d_V'%i for i in range(1,9)),comments='')
