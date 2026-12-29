"""Render orthogonal slices of the reconstructed receiver volumes and a standalone viewer."""
import base64, json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse,Circle
from matplotlib.lines import Line2D

out=Path('results/tomography/overnight')
plt.rcParams.update({'font.family':'DejaVu Sans','text.color':'#18354c','axes.titleweight':'bold'})
methods=['All receivers','Same side  ·  ≤60°','Opposite side  ·  ≥120°']
solvers=['openEMS  ·  4.28 ns','Rust ems  ·  4.28 ns','Rust ems  ·  6.16 ns']


def maps(name):
    d=np.load(out/(name+'.npz'))
    images=d['images']
    # Each row has its own scale. Preserve relative magnitudes across columns.
    limits=[max(a.max() for a in images[k::2]) for k in (0,1)]
    if name=='comparison':
        limits[1]=max(images[1].max(),images[3].max())
    return np.array([a/(a.max() if name=='comparison' and k==5 else limits[k%2]) for k,a in enumerate(images)])


def render(key):
    a=maps(key)
    full=key=='full'
    titles=methods if full else solvers
    fig,axs=plt.subplots(2,3,figsize=(11.4,8.8))
    fig.subplots_adjust(left=.093,right=.90,bottom=.11,top=.84,wspace=.085,hspace=.22)
    fig.text(.055,.937,'What the ring receives' if full else 'The same eight transmitters in both solvers',
             size=21,weight='bold')
    msg=('64 transmitter sites across eight levels' if full else '8 sites at z = 28 mm')+'   /   H + V   /   13 frequencies from 2.400 to 2.480 GHz'
    fig.text(.055,.896,msg,size=11)
    for j,title in enumerate(titles):
        for r in range(2):
            vol=a[2*j+r]
            ax=axs[r,j]
            m=ax.imshow(vol[:,:,20].T,extent=(-205,205,-205,205),origin='lower',
                cmap='inferno',vmin=0,vmax=1,interpolation='bilinear')
            ax.add_patch(Ellipse((0,0),320,220,fill=False,ec='white',lw=1,ls='--',alpha=.8))
            if r:
                ax.add_patch(Circle((79,12),15,ec='#50f6fc',fill=False,lw=1.8))
                x,y=np.unravel_index(vol[:,:,20].argmax(),(41,41))
                ax.scatter((x-20)*10,(y-20)*10,s=70,c='white',marker='+',lw=1.6)
            ax.set_xticks([-150,0,150])
            ax.set_yticks([-150,0,150])
            ax.tick_params(length=2,labelsize=9,labelleft=j==0,labelbottom=r==1)
            if j==0:
                ax.set_ylabel(['Torso − empty','Insert − torso'][r],fontsize=12,weight='bold',labelpad=11)
            if r==0:ax.set_title(title,pad=11,fontsize=12)
    cb=fig.colorbar(m,cax=fig.add_axes([.92,.21,.012,.54]))
    cb.set_label('Relative magnitude',size=10)
    fig.text(.094,.058,'Axial plane at z = 0 mm     /     Dashed line = phantom outline     /     Cyan = actual insert     /     + = slice peak',size=10)
    fig.text(.094,.026,'Each row has its own scale.' if full else 'Each row has its own scale. The 6.16 ns insert panel is normalized separately.',size=9,color='#486479')
    fig.savefig(out/(key+'.png'),dpi=160)
    plt.close(fig)


def viewer():
    labels=['openEMS • '+x for x in methods]+[x+' • 8 sites' for x in solvers]
    palette=(plt.get_cmap('inferno')(np.linspace(0,1,256))[:,:3]*255).astype(int)
    data=np.vstack([maps('full'),maps('comparison')])
    doc="""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>RingLab | 3D slices</title>
<style>body{background:#101e30;color:#edf4ff;font:16px system-ui;max-width:1040px;margin:4vw auto;padding:0 20px}h1{font-size:32px}p{line-height:1.6;color:#bed0e6}select,button{padding:10px;font:inherit;border-radius:6px;background:#e6f1fa;color:#18354c}input{width:55%;vertical-align:middle}section{display:grid;grid-template-columns:1fr 1fr;gap:20px}canvas{width:100%;background:black}strong{color:#6af1f6} @media(max-width:650px){section{grid-template-columns:1fr}}</style>
<h1>RingLab • reconstructed volume</h1>
<p>13 frequencies, both polarizations, 10 mm voxel spacing. Each view spans −200 to +200 mm on both axes. The origin is at the center.</p>
<select id="case"></select> <select id="axis"><option>XY • axial</option><option>XZ • coronal</option><option>YZ • sagittal</option></select>
<p><input id="slice" type="range" min="0" max="40" value="20"> <output id="value"></output> <button id="reset">Center</button></p>
<section><div><h3>Torso − empty</h3><canvas id="a" width="492" height="492"></canvas></div><div><h3>Insert − torso</h3><canvas id="b" width="492" height="492"></canvas></div></section>
<p>The insert view has its own magnification. The first three options share scales. The matched solver pair shares separate scales. The 6.16 ns insert is normalized independently. <strong>Cyan marks the known sphere</strong> only where the slice intersects it. The outline is added after reconstruction.</p>
<script>
const el=id=>document.getElementById(id), data=atob('DATA'), colors=PALETTE, labels=LABELS;
labels.forEach((s,i)=>el('case').add(new Option(s,i)));
function draw(){
 const n=+el('slice').value,p=el('axis').selectedIndex,axis=2-p,v=(n-20)*10;
 el('value').textContent='zyx'[p]+' = '+v+' mm';
 ['a','b'].forEach((name,r)=>{
 const ctx=el(name).getContext('2d'),start=(2*el('case').selectedIndex+r)*41**3;
 for(let i=0;i<41;i++)for(let j=0;j<41;j++){
 const [x,y,z]=[[i,j,n],[i,n,j],[n,i,j]][p];
 const c=data.charCodeAt(start+x*1681+y*41+z);
 ctx.fillStyle='rgb('+colors[c]+')';ctx.fillRect(12*i,12*(40-j),12,12)}
 const q=[79,12,0],delta=v-q.splice(axis,1)[0];
 if(r && Math.abs(delta)<=15){ctx.beginPath();ctx.arc(246+q[0]*1.2,246-q[1]*1.2,Math.sqrt(225-delta*delta)*1.2,0,2*Math.PI);ctx.strokeStyle='#50f6fc';ctx.lineWidth=2;ctx.stroke()}
 })}
document.oninput=draw;el('reset').onclick=()=>{el('slice').value=20;draw()};draw();
</script>"""
    payload=base64.b64encode(np.rint(data*255).astype('u1').tobytes()).decode()
    (out/'slices.html').write_text(doc.replace('LABELS',json.dumps(labels)).replace('PALETTE',json.dumps(palette.tolist())).replace('DATA',payload))


if __name__=='__main__':
    render('full')
    if (out/'comparison.npz').exists():
        render('comparison')
        viewer()
