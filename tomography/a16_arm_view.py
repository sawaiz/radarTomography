"""Static comparisons and an offline rotatable viewer with linked axial slices."""
import csv
import json
import numpy as np
from plotly.offline import get_plotlyjs
import matplotlib.pyplot as plt
from .a16_arm import out
bg='#0b1725'
fg='#edf5ff'
muted='#a3bdd2'
plt.rcParams.update({"figure.facecolor":bg,"axes.facecolor":bg,"text.color":fg,"axes.labelcolor":muted,"xtick.color":muted,"ytick.color":muted,"axes.edgecolor":bg})
vol={}
scores={}
for base,table in [('volumes','scores'),('calibrated','calibration'),('shadow','shadow')]:
    vol.update(dict(np.load(out/(base+'.npz'))))
    for row in csv.DictReader(open(out/(table+'.csv'))):
        key='_'.join(row[x] for x in ('case','band','channel','rows'))
        scores[key]=float(row['r'])
def scale(k):
    v=vol[k]
    return np.clip(v/max(np.percentile(v[vol['roi']],99.8),1e-8),0,1)

def slices():
    fig,ax=plt.subplots(2,6,figsize=(14,7.65),gridspec_kw={'height_ratios':[1,1.82]})
    fig.subplots_adjust(left=.052,right=.986,bottom=.126,top=.805,wspace=.07,hspace=.095)
    fig.text(.05,.926,'16 × 8    /    Forearm reconstruction',size=22,weight='bold')
    fig.text(.05,.876,'All rows   •   HH + HV + VH + VV   •   Simulated RF   •   10 mm reconstruction grid',size=13,color=muted)
    keys=['truth','control_B_quad_all','cal1_B_quad_all','shadow_L_quad_all','shadow_H_quad_all','shadow_B_quad_all']
    for i,(k,title) in enumerate(zip(keys,['Phantom','Weak control','Lossy scatter','Transmission','Transmission','Transmission'])):
        v=scale(k)
        label=['Reference','Both bands','Both · drift fit','2.4 GHz','5.8 GHz','Both bands'][i]
        ax[0,i].set_title(title+'\n'+label,size=12,color=fg,pad=8)
        for j,(im,ext) in enumerate([(v[:,:,15].T,85),(v[:,8,:].T,155)]):
            a=ax[j,i]
            a.imshow(im,origin='lower',extent=(-85,85,-ext,ext),cmap='inferno',interpolation='nearest',vmin=0,vmax=1)
            a.set_xticks([] if not j else [-60,0,60])
            a.set_yticks(([-100,0,100] if j else [-60,0,60]) if not i else [])
            a.tick_params(labelsize=8,length=0)
            if not i:a.set_ylabel('Z (mm)' if j else 'Y (mm)')
        ax[1,i].set_xlabel('X (mm)' if not i else f'r = {scores[k]:.3f}',fontsize=12,color=fg)
    fig.text(.05,.032,'Center slices at z = 0 and y = 0. Brightness scaled per volume. r measures 3D correlation with the reference, including background.',color=muted,fontsize=11)
    fig.savefig(out/'forearm.png',dpi=155)
    plt.close(fig)
    fig,ax=plt.subplots(1,3,figsize=(14,4.7))
    fig.subplots_adjust(left=.075,right=.979,top=.72,bottom=.17,wspace=.44)
    fig.text(.052,.88,'What changes the reconstruction?',size=21,weight='bold')
    fig.text(.052,.792,'Volume correlation r     /     Columns show 2.4 GHz, 5.8 GHz and both bands',size=12,color=muted)
    for a,(title,fmt,rows,names) in zip(ax,[
        ('Weak control','control_{}_{}_all',['HH','VV','HV','VH','co','quad'],['HH','VV','HV','VH','HH + VV','All four']),
        ('Transmission','shadow_{}_{}_all',['HH','VV','HV','VH','co','quad'],['HH','VV','HV','VH','HH + VV','All four']),
        ('Transmission · all feeds','shadow_{}_quad_{}',['same','near','cross','all'],['Same row','Same + next','Cross only','All rows'])]):
        m=np.array([[scores[fmt.format(b,r)] for b in 'LHB'] for r in rows])
        a.imshow(m,aspect='auto',cmap='viridis',vmin=.42,vmax=.92)
        for (i,j),val in np.ndenumerate(m):
            a.text(j,i,f'{val:.3f}',ha='center',va='center',color=bg if val>.74 else 'white',weight='bold')
        a.set_xticks(range(3),['2.4','5.8','Both'])
        a.set_yticks(range(len(rows)),names)
        a.tick_params(length=0,pad=7)
        a.set_xlabel(title,color=fg,size=13,labelpad=10)
    fig.savefig(out/'comparison.png',dpi=145)
    plt.close(fig)

def viewer():
    items={'Reference':scale('truth')}
    for tag,title in [('shadow','Transmission'),('cal1','Lossy · drift fit'),('cal64','Lossy · fit + 64 averages'),
                      ('lossy','Lossy · raw'),('clean','Lossy · clean'),('control','Weak control')]:
        for b,bname in [('B','Both bands'),('L','2.4 GHz'),('H','5.8 GHz')]:
            for p in ['quad','co','HH','VV','HV','VH']:
                for m in ['all','near','same','cross']:
                    k=f'{tag}_{b}_{p}_{m}'
                    if k not in scores:continue
                    name=f'{title} / {bname} / {p} / {m} / r {scores[k]:.3f}'
                    items[name]=scale(k)
    payload=json.dumps({n:np.rint(a.ravel()*255).astype(int).tolist() for n,a in items.items()},separators=(',',':'))
    page="""<!doctype html><meta charset="utf-8"><title>A16 | Synthetic forearm</title>
<style>body{background:#0b1725;color:#edf5ff;font:16px system-ui;margin:2.5% 5%}p{color:#aac4dc}select{font:inherit;padding:6px;max-width:100%}input{vertical-align:middle}#grid{display:grid;grid-template-columns:1fr 1fr;text-align:center}section{min-width:0}section div{height:46vh}canvas{width:24vh;image-rendering:pixelated}label{display:inline-block;margin:12px}</style>
<script>LIBRARY</script>
<h2>A16 &nbsp; / &nbsp; 16 × 8 synthetic forearm</h2>
<p>Drag each surface to rotate. Compare the same axial slice below. Each volume has its own brightness scale. All lengths in mm.</p>
<select id="pick"></select><label>Surface <input type="range" min="10" max="90" value="40" id="level"><span id="percent"></span></label>
<label>Slice <input type="range" min="0" max="30" value="15" id="slice"><span id="depth"></span></label>
<main id="grid"><section>Reference<div id="ref"></div><canvas id="left" width="17" height="17"></canvas></section>
<section>Reconstruction<div id="rec"></div><canvas id="right" width="17" height="17"></canvas></section></main>
<p>quad = all four feed pairs · co = HH and VV · near = same and adjacent rows · cross = different rows only. Each outline depends on the selected threshold. Simulated data only.</p>
<script>
const data=PAYLOAD, el=id=>document.getElementById(id),pick=el('pick'),level=el('level'),sl=el('slice');
Object.keys(data).slice(1).forEach(n=>pick.add(new Option(n,n)));
const x=[],y=[],z=[];
for(let i=-8;i<=8;i++)for(let j=-8;j<=8;j++)for(let k=-15;k<=15;k++){x.push(i*10);y.push(j*10);z.push(k*10)}
function draw(id,v){
 const iso=+level.value*2.55;
 Plotly.react(id,[{type:'isosurface',x,y,z,value:v,isomin:iso,isomax:iso+.1,surface:{count:1},colorscale:id==='ref'?'Teal':'YlOrRd',showscale:false,opacity:.8,caps:{x:{show:false},y:{show:false},z:{show:false}}}],
 {paper_bgcolor:'#0b1725',font:{color:'#aac4dc'},margin:{l:0,r:0,b:0,t:0},uirevision:'stay',scene:{aspectmode:'data',camera:{eye:{x:1.55,y:-1.55,z:.7}}}},{responsive:true,displaylogo:false})}
function slices(){
 el('depth').textContent=(sl.value-15)*10+' mm';
 for(const [id,v] of [['left',data.Reference],['right',data[pick.value]]]){
 const c=el(id).getContext('2d');
 for(let i=0;i<17;i++)for(let j=0;j<17;j++){
 const n=v[(i*17+j)*31+(+sl.value)]/255;
 c.fillStyle='rgb('+Math.min(255,450*n)+','+Math.round(230*n*n)+','+Math.round(100*Math.sin(n*3)+30*n)+')';c.fillRect(i,16-j,1,1)}}}
function show(){el('percent').textContent=level.value+'%';draw('ref',data.Reference);draw('rec',data[pick.value]);slices()}
pick.onchange=level.onchange=show;sl.oninput=slices;show();
</script>"""
    (out/'explore.html').write_text(page.replace('PAYLOAD',payload).replace('LIBRARY',get_plotlyjs()))
if __name__=='__main__':
    slices()
    viewer()
