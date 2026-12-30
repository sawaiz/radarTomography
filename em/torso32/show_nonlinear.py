"""Render the saved reconstruction with shared proxy scaling."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

out=Path('results/tomography/night1230/nonlinear')
d=np.load(out/'density.npz')
report=json.loads((out/'metrics.json').read_text())
items=[
    ('full','Previous','Full 13.06 ns transmission'),
    ('nonlinear','Nonlinear','Early loss + repeated scattering'),
    ('conductivity','Phantom','Conductivity in S/m • scoring only'),
    ('early','Early only','Gated transmission'),
    ('seed','Starting map','Smoothed early map × fitted outline'),
    ('shape_only','Shape prior','Early loss + outline constraint'),
    ('born','Single scattering','Early loss + first Born echoes'),
    ('short','Previous short','4.28 ns transmission'),
    ('outline','Outer shape','Soft support from early shadows')]
cap=1.5
def scale(k):
    return dict(conductivity=d['conductivity'].max(),outline=1.).get(k,cap)
vol=[np.clip(d[k]/scale(k),0,1) for k,_,_ in items]
palette=np.rint(plt.get_cmap('magma')(np.linspace(0,1,256))[:,:3]*255).astype(int)
doc=Path(__file__).with_name('density_view.html').read_text()
doc=doc.replace('Inside the simulated ring','Early transmission and late echoes')
doc=doc.replace('let panels=[2,3,4]','let panels=[0,1,2]').replace('sel.selectedIndex=i+2','sel.selectedIndex=i')
doc=doc[:doc.index('<footer>')]+"""<footer><p>Attenuation maps share a scale from 0 to 1.5 Np per 100 mm. The outline ranges from 0 to 1. Phantom conductivity spans 0 to 2.536 S/m. The grid samples 20 × 20 × 28 mm. The wave calculation uses a coarser grid. No organ identification is established.</p></footer>
"""+doc[doc.index('<script>'):]
doc=doc[:doc.index('const descriptions=')]+'const descriptions='+json.dumps([s for _,_,s in items])+';\n'+doc[doc.index('let panels='):]
for a,b in [('__FIELDS__',np.rint(np.array(vol)*255).astype('u1').reshape(len(items),-1).tolist()),
            ('__LABELS__',[s for _,s,_ in items]),('__PALETTE__',palette.tolist())]:
    doc=doc.replace(a,json.dumps(b,separators=(',',':')))
(out/'density.html').write_text(doc)
ink='#163049'
fig,ax=plt.subplots(3,5,figsize=(13.5,9.6))
fig.subplots_adjust(left=.091,right=.98,top=.816,bottom=.112,wspace=.04,hspace=.05)
fig.text(.091,.932,'How much do late echoes add?',weight='bold',fontsize=23,color=ink)
fig.text(.091,.892,'32 × 8 ring   /   32 horizontal transmitters   /   2.400–2.480 GHz   /   Central planes through the same volume',fontsize=12,color=ink)
for col,j in enumerate([0,4,6,1,2]):
    key,name,note=items[j]
    for i,(axis,idx) in enumerate([(2,7),(1,10),(0,10)]):
        a=ax[i,col]
        a.imshow(np.take(vol[j],idx,axis=axis).T,origin='lower',cmap='magma',vmin=0,vmax=1,interpolation='nearest')
        a.set(xticks=[],yticks=[])
        a.set_aspect(1 if i==0 else 1.4)
        for line in a.spines.values():line.set_visible(False)
        if not i:a.set_title(name,fontsize=13,weight='bold',color=ink,pad=10)
        if not col:a.set_ylabel(['Axial   ·   XY','Coronal   ·   XZ','Sagittal   ·   YZ'][i],fontsize=12,color=ink)
    if key!='conductivity':
        score=report['all_links']['scores'][key]['internal']
        ax[2,col].set_xlabel(f'Interior r = {score:.3f}',color=ink,fontsize=11)
fig.text(.091,.034,'First four columns share an attenuation scale (0–1.5 Np per 100 mm). The reference uses conductivity (0–2.54 S/m).',color=ink,fontsize=11)
fig.savefig(out/'slices.png',dpi=155)
