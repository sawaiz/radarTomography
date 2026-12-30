"""Score independent scans and compare representative volumes."""
import sys
from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
import json,csv
out=Path('results/tomography/replay')
root=Path('build/replay')
m=np.load(out/'volumes.npz')
p=np.stack(np.meshgrid(*[m['grid']]*3,indexing='ij'),axis=-1)
v=np.load(out.parent/'night1230/nonlinear/density.npz')
support=map_coordinates(v['outline'],((p+[200,200,196])/[20,20,28]).transpose(3,0,1,2),order=1)>.5
rows=[]
for b in ['lo','hi']:
    for j in range(4):
        file=f'{b}{j}.csv'
        local=np.loadtxt(root/file,delimiter=',',skiprows=1)
        remote=local if "--local" in sys.argv else np.loadtxt(root/'chimera'/file,delimiter=',',skiprows=1)
        np.testing.assert_allclose(remote,local,rtol=1.e-6)
        for k,name in enumerate(['raw','corrected','whitened'],1):
            cal,null,change=remote[:,k].reshape(3,128)
            cut=np.quantile(cal,.95)
            rows.append(dict(band=b,profile=j,metric=name,threshold=cut,
                        false_alarms=int((null>cut).sum()),hits=int((change>cut).sum()),
                        auc=float((change[:,None]>null).mean()),first_trigger=bool(change[0]>cut)))
with (out/'detection.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
    w.writeheader();w.writerows(rows)
fig,ax=plt.subplots(3,6,figsize=(17,9.7))
fig.subplots_adjust(left=.077,right=.982,top=.81,bottom=.115,wspace=.065,hspace=.19)
ink='#17344a'
fig.text(.077,.936,'When does a change support a location?',fontsize=24,weight='bold',color=ink)
fig.text(.077,.885,'First held-out example per scenario    /    Maximum along Z in rows 1–2 and along Y in row 3    /    Each view scaled to its own peak',fontsize=12,color=ink)
summary={}
for col,(key,title) in enumerate(zip(['clean','0_false','0_true','1_true','2_true','3_true'],
        ['Previous ideal','35 dB · no change','35 dB','60 dB','85 dB','110 dB'])):
    trigger=key=='clean' or (key!='0_false' and rows[3*int(key[0])+2]['first_trigger'])
    x=m['hi'+key]
    peak=p[support][x[support].argmax()]
    err=np.linalg.norm(peak-[79,12,0])
    summary[key]=dict(trigger=trigger if col not in [0,1] else None,masked_peak=peak.tolist(),diagnostic_mm=err if col!=1 else None)
    for i,(band,axis) in enumerate([('lo',2),('hi',2),('hi',1)]):
        a=ax[i,col]
        values=m[band+key]
        if i==2:values=values*support
        a.imshow(values.max(axis=axis).T,origin='lower',extent=(-205,205,-205,205),cmap='magma',vmin=0,vmax=values.max())
        a.set(xticks=[],yticks=[])
        if col!=1:a.add_patch(Circle((79,12 if axis==2 else 0),15,fill=False,edgecolor='#4df9de',lw=1.5))
        if not i:a.set_title(title,fontsize=12,color=ink,weight='bold',pad=10)
        if i==2:
            if trigger:a.plot(peak[0],peak[2],'+w',ms=12,mew=2)
            a.set_xlabel(f'{err:.1f} mm miss' if trigger else ('Control' if col==1 else 'No trigger'),color=ink,fontsize=12)
        if not col:a.set_ylabel(['915 MHz  /  XY','2.4 GHz  /  XY','2.4 GHz  /  XZ\ninside outline'][i],fontsize=12,color=ink)
fig.text(.077,.032,'Cyan circle = projected 30 mm inclusion    •    White cross = high-band peak inside the prior outline    •    85 and 110 dB are precision controls',color=ink,fontsize=12)
fig.savefig(out/'comparison.png',dpi=155)
(out/'cascade.json').write_text(json.dumps(summary,indent=2)+'\n')
# Render the archived 41^3 volumes directly, keeping the global search domain visible.
doc=(Path(__file__).parents[1]/'torso32/density_view.html').read_text()
doc=doc.replace('Inside the simulated ring','Change imaging under drift')
doc=doc.replace('let panels=[2,3,4]','let panels=[0,1,2]').replace('sel.selectedIndex=i+2','sel.selectedIndex=i')
doc=doc.replace('max="14" value="7"','max="40" value="20"').replace('[10,10,7]','[20,20,20]').replace('[20,20,28]','[10,10,10]')
doc=doc.replace('x<21','x<41').replace('y<21','y<41').replace('z<15','z<41')
doc=doc.replace('(x-10)*20,(y-10)*20,(z-7)*28','(x-20)*10,(y-20)*10,(z-20)*10')
doc=doc.replace('*21+', '*41+').replace(')*15+',')*41+').replace('axis==2?21:15','41').replace('400*x/21','400*x/41').replace('/ny,20,','/ny,10,')
doc=doc.replace("el('plane').selectedIndex===0?14:20",'40').replace('arc(x,y,12','arc(x,y,6')
doc=doc[:doc.index('<footer>')]+"""<footer><p>Each map uses its own maximum. The no-change maps show false peaks from drift and noise. The outline constrains only the masked views. A bright spot alone is insufficient evidence of a change. The 85 and 110 dB cases are idealized controls.</p></footer>
"""+doc[doc.index('<script>'):]
keys=['hiclean','hi0_true','hi2_true','hi0_false','hi1_true','hi3_true','loclean','lo0_false','lo0_true','lo1_true','lo2_true','lo3_true']
vol=[m[k] for k in keys]
labels=[('2.4 GHz' if k[:2]=='hi' else '915 MHz')+' · '+{'clean':'Ideal','0_true':'35 dB','0_false':'35 dB null','1_true':'60 dB','2_true':'85 dB','3_true':'110 dB'}[k[2:]] for k in keys]
for j in [0,1,2,4,5]:
    labels.append(labels[j]+' · masked')
    vol.append(vol[j]*support)
notes=['13 tones • no inclusion' if 'null' in name else '13 tones • inclusion present' for name in labels]
doc=doc[:doc.index('const descriptions=')]+'const descriptions='+json.dumps(notes)+';\n'+doc[doc.index('let panels='):]
palette=np.rint(plt.get_cmap('magma')(np.linspace(0,1,256))[:,:3]*255).astype(int)
for k,val in [('__FIELDS__',[np.rint(x.ravel()/x.max()*255).astype('u1').tolist() for x in vol]),
              ('__LABELS__',labels),('__PALETTE__',palette.tolist())]:
    doc=doc.replace(k,json.dumps(val,separators=(',',':')))
(out/'change.html').write_text(doc)
