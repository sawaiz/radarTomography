"""Make a self-contained viewer and a static comparison from the saved estimate."""
import base64,json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import colors
import numpy as np
from check_volume import sections
from reconstruct_field import out,snap,nodes,f
from field_sections import CASES

data=np.load(out/'volume.npz')
vol=data['fields']
x,y,z=[data[k] for k in 'xyz']
titles=['Empty reference','Across the torso','Oblique source','Elevated source']
fg='#eff5ff'; muted='#a2b7d0'; bg='#081422'; accent='#69e5ce'
plt.rcParams.update({'font.family':'DejaVu Sans','text.color':fg,'axes.labelcolor':muted,
 'xtick.color':muted,'ytick.color':muted,'axes.edgecolor':'#284261','axes.facecolor':bg,
 'figure.facecolor':bg,'font.size':10})
color=plt.get_cmap('turbo')
norm=colors.Normalize(-30,15,clip=True)
def db(v):return 20*np.log10(np.maximum(np.linalg.norm(v,axis=-1),1e-24))
def measured(i):
    tx,pol,empty=CASES[i]
    k=[''.join(x) for x in snap['keys']].index(str(tx)+pol)
    e,s,_=snap['fields'][k,:,f]
    ref=np.sqrt(np.mean(np.sum(abs(e)**2,axis=1)))
    return ref,db((e if empty else e+s)/ref)
def viewer():
    demos=[]
    for i,(tx,pol,empty) in enumerate(CASES):
        ref,rx=measured(i)
        v=vol[i]/ref
        t=v[...,{128:1,124:2,216:0}[tx]]*(1 if pol=='V' else -1)
        # Byte 0 marks excluded samples. Asinh packing preserves weak wavefronts.
        pack=lambda q:np.nan_to_num(np.round(1+254*np.clip(q,0,1))).astype('uint8')
        stream=np.stack([pack(norm(db(v))),pack(.5+np.arcsinh(t.real)/5),pack(.5+np.arcsinh(t.imag)/5)],-1)
        demos.append(dict(title=titles[i],tx=tx,pol=pol,rx=np.round(rx,2).tolist(),
                          field=base64.b64encode(stream.tobytes()).decode()))
    lut=lambda name:(plt.get_cmap(name)(np.linspace(0,1,256))[:,:3]*255).round().astype(int).tolist()
    info=dict(cases=demos,nodes=nodes.round(3).tolist(),amp=lut('turbo'),signed=lut('RdBu_r'))
    template=Path(__file__).with_name('field_view.html').read_text()
    (out/'viewer.html').write_text(template.replace('/*PAYLOAD*/',json.dumps(info,separators=(',',':'))))
def static():
    fig=plt.figure(figsize=(15,10))
    def title(x0,y0,s,size,c=fg):fig.text(x0,y0,s,fontsize=size,color=c,weight='bold')
    title(.045,.951,'RINGLAB    /    OPENEMS      •      2.437 GHz      /      32 × 8 ARRAY',11,accent)
    title(.045,.901,'Reconstructing the field around the torso',26)
    fig.text(.046,.867,'Three intersecting sections of the fitted volume. Colored dots show simulated H/V receiver readings. The star marks the transmitter.',fontsize=12,color=muted)
    for j,(i,label) in enumerate([(1,'128 H   ·   side'),(2,'124 V   ·   oblique'),(3,'216 H   ·   elevated')]):
        tx=CASES[i][0]
        ref,rx=measured(i)
        level=db(vol[i]/ref)
        x0=.024+j*.323
        title(x0+.035,.811,'TX '+label,14)
        ax=fig.add_axes([x0,.444,.306,.362],projection='3d')
        ax.set_proj_type('ortho');ax.view_init(30,-59)
        ax.set_box_aspect((1,1,.60),zoom=1.34)
        ax.set(xlim=(-360,360),ylim=(-360,360),zlim=(-210,210));ax.set_axis_off()
        for row in range(8):
            pts=nodes[np.r_[np.arange(32)+row*32,row*32]]
            ax.plot(*pts.T,lw=.42,c='#789aba',alpha=.35)
        # Split at the intersections to allow painter sorting.
        for axis,ix in [(2,19),(0,34),(1,34)]:
            idx=[a for a in range(3) if a!=axis]
            arr=[x,y,z]
            for a in [0,1]:
                for b in [0,1]:
                    v=[]
                    for d,h in zip(idx,[a,b]):
                        u=arr[d];v.append(u[:len(u)//2+1] if h==0 else u[len(u)//2:])
                    xy=np.meshgrid(*v,indexing='ij')
                    q=[None]*3;q[idx[0]],q[idx[1]]=xy;q[axis]=np.zeros_like(xy[0])
                    shade=level[(q[0]//10+34).astype(int),(q[1]//10+34).astype(int),(q[2]//10+19).astype(int)]
                    ax.plot_surface(*q,facecolors=color(norm(shade)),shade=False,rstride=1,cstride=1,linewidth=0,antialiased=False)
        pts=np.delete(nodes,tx,axis=0)
        for mask in [pts[:,1]<0,pts[:,1]>=0]:
            ax.scatter(*pts[mask].T,c=rx[mask],cmap=color,norm=norm,s=11,edgecolors=bg,linewidths=.25,depthshade=False)
        ax.scatter(*nodes[tx],marker='*',s=210,c=accent,edgecolors='white',depthshade=False)
    title(.046,.416,'Independent check    /    TX 124 V at z = 0 mm',14)
    r,p,m=next((r,p,m) for i,plane,r,p,m in sections() if i==2 and plane=='axial')
    ref,_=measured(2)
    for j,(a,label) in enumerate([(db(p/ref),'Receiver fit'),(db(r/ref),'openEMS repeat'),(abs(db(p)-db(r)),'Absolute magnitude error')]):
        ax=fig.add_axes([.067+j*.317,.121,.227,.258])
        artist=ax.imshow(np.where(m,a,np.nan).T,extent=(-345,345,-345,345),origin='lower',cmap=color if j<2 else 'magma',norm=norm if j<2 else colors.Normalize(0,6))
        ax.set_title(label,pad=6,fontsize=11)
        ax.set_xticks([]);ax.set_yticks([])
        if j!=0:
            c=fig.colorbar(artist,cax=fig.add_axes([ax.get_position().x1+.012,.136,.009,.224]),ticks=([-30,-15,0,15] if j==1 else [0,2,4,6]))
            c.set_label('dB vs empty RX RMS' if j==1 else 'dB error (clipped at 6)')
    fig.text(.046,.067,'Blank regions exclude tissue, its boundary, the source near field and points outside the array. Field colors show the vector magnitude relative to each empty run.',fontsize=10,color=muted)
    fig.text(.046,.036,'The known outer envelope constrains the fit. The interior organs and the openEMS sections were withheld from reconstruction.',fontsize=10,color=muted)
    fig.savefig(out/'comparison.png',dpi=140)
if __name__=='__main__':
    static()
    viewer()
