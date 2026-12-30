"""Plot the 32-TX density and 30 mm differential experiments."""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
from density import pos

root=Path('results/tomography/night1230')
out=root/'vector'
old=np.load(root/'nonlinear/density.npz')
low=np.load(out/'rust32_loss.npz')
changes=np.load(out/'rust32.npz')
prior=np.load(out/'change.npz')
np.testing.assert_allclose(low['high'],old['full'],atol=1e-6)
np.testing.assert_allclose(changes['highboth'],prior['HV_both'],rtol=1e-5)
maps={'Full window':old['full'],'Scalar':old['nonlinear'],'Vector':np.load(out/'vector_split.npz')['vector'],
      '915 MHz':low['sub'],'Two-band seed':np.load(out/'vector_split_sub.npz')['vector'],'Phantom':old['conductivity']}
inserts={'Short HH':prior['short'],'Full HH':prior['HH'],'Vector RX':changes['highboth'],
         '915 MHz':changes['subboth'],'Two bands':changes['joint'],'915 weighted':changes['subweighted']}
roi=(pos[...,0]/160)**2+(pos[...,1]/110)**2
corr=lambda a,b:float(np.corrcoef(a.ravel(),b.ravel())[0,1])
scores={}
for name,x in maps.items():
    scores[name]={'outline':corr(x,roi<=1)}
    for r in [1,.8,.6]:
        scores[name][str(r)]=corr(x[roi<=r*r],old['conductivity'][roi<=r*r])
(out/'compare.json').write_text(json.dumps(scores,indent=2)+'\n')
ink='#112d43'
fig,axes=plt.subplots(4,6,figsize=(16,12))
fig.subplots_adjust(left=.07,right=.98,top=.88,bottom=.08,wspace=.055,hspace=.30)
fig.text(.07,.953,'Torso attenuation and the 30 mm change',fontsize=24,weight='bold',color=ink)
fig.text(.07,.92,'32 transmitters  /  8 layers  /  255 receivers per transmission     •     The lower half of each column is a separate change experiment.',fontsize=12,color=ink)
for block,series in enumerate((maps,inserts)):
    for j,(name,x) in enumerate(series.items()):
        grid=np.arange(-200,201,10) if block else None
        if block:
            ij=np.unravel_index(x.argmax(),x.shape)
            peak=grid[np.array(ij)]
            text=f'Miss  {np.linalg.norm(peak-[79,12,0]):.1f} mm'
        else:
            text=f"Interior r   {scores[name]['1']:.3f}" if name!='Phantom' else "Reference only"
        for row in range(2):
            a=axes[2*block+row,j]
            axis=2-row
            extent=(-205,205,-205,205) if block else (-210,210,-210,210)
            cap=x.max() if block or name=='Phantom' else 1.5
            a.imshow(np.take(x,x.shape[axis]//2,axis=axis).T,origin='lower',cmap='magma',extent=extent,vmin=0,vmax=cap,interpolation='nearest')
            if block:
                a.add_patch(Circle((79,12 if not row else 0),15 if not row else 9,fill=False,edgecolor='#28ffe6',lw=1.6))
                a.plot(peak[0],peak[1+row],marker='+',color='white',ms=11,mew=1.7)
            a.set(xticks=[],yticks=[])
            if not row:a.set_title(name,color=ink,weight='bold',fontsize=13)
            else:a.set_xlabel(text,color=ink,fontsize=11)
            if not j:a.set_ylabel(('Change' if block else 'Density')+'  /  '+('XZ' if row else 'XY'),fontsize=11,color=ink)
fig.text(.07,.023,'Central planes   •   Attenuation 0–1.5 Np per 100 mm   •   Phantom 0–2.54 S/m   •   Changes scaled to their own maxima   •   Cyan = sphere section   /   + = projected peak',fontsize=11,color=ink)
fig.savefig(out/'compare.png',dpi=140)
# Share the existing viewer and resample change maps only for display.
from scipy.ndimage import map_coordinates
series=list(maps.items())
series.extend(('Change · '+k,map_coordinates(x,((pos+200)/10).transpose(3,0,1,2),order=1)) for k,x in inserts.items())
doc=Path(__file__).with_name('density_view.html').read_text()
doc=doc.replace('Inside the simulated ring','Vector and lower-band comparisons')
doc=doc.replace('let panels=[2,3,4]','let panels=[1,2,4]').replace('sel.selectedIndex=i+2','sel.selectedIndex=[1,2,4][i]')
doc=doc[:doc.index('<footer>')]+"""<footer><p>Torso maps share a scale of 0–1.5 Np per 100 mm. The phantom uses conductivity. Change maps are individually normalized and resampled to the display grid. Use the original 10 mm volumes for localization.</p></footer>
"""+doc[doc.index('<script>'):]
notes=['Full 2.4 GHz HH','Gated nonlinear HH','Separate H/V gains','Rust • full HH','Vector + 915 MHz prior','Reference conductivity']+['Differential magnitude']*len(inserts)
doc=doc[:doc.index('const descriptions=')]+'const descriptions='+json.dumps(notes)+';\n'+doc[doc.index('let panels='):]
values=[np.clip(x/(1.5 if j<5 else x.max()),0,1) for j,(_,x) in enumerate(series)]
palette=np.rint(plt.get_cmap('magma')(np.linspace(0,1,256))[:,:3]*255).astype(int)
for key,value in [('__FIELDS__',np.rint(np.array(values)*255).astype('u1').reshape(len(values),-1).tolist()),
                  ('__LABELS__',[k for k,_ in series]),('__PALETTE__',palette.tolist())]:
    doc=doc.replace(key,json.dumps(value,separators=(',',':')))
(out/'compare.html').write_text(doc)
