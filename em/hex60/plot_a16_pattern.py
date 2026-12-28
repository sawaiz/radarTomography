"""From repo root, run after a16_pattern.m, openEMS and a16_far.m."""
import json
from pathlib import Path
import shutil
import h5py
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from plotly.subplots import make_subplots
import plotly.graph_objects as go

out = Path('results/a16_pattern')
out.mkdir(exist_ok=True, parents=True)
bg = '#091729'
fg = '#ecf6ff'
sub = '#acc4dc'
norm = Normalize(-20, 0, clip=True)
cmap = plt.get_cmap('turbo')
fig = plt.figure(figsize=(12, 7), facecolor=bg)
interactive = make_subplots(rows=1, cols=2, specs=[[{'type':'surface'}]*2],
                            horizontal_spacing=.015, subplot_titles=['2.44 GHz · Ring H','5.80 GHz · Patch H'])
report = {}
for k, (band, freq, name) in enumerate([('low',2.44,'Hexagonal ring'),('high',5.80,'Central patch')]):
    source = Path('build/loc16')/band
    for filename in ['geometry.xml','solver.log','nf.h5','nf.xml']:
        shutil.copyfile(source/filename, out/(band+'_'+filename))
    with h5py.File(source/'nf.h5') as h:
        group = h['nf2ff']
        def field(axis):
            fd = group['E_'+axis+'/FD']
            return (fd['f0_real'][()] + 1j*fd['f0_imag'][()]).squeeze().T
        et, ep = field('theta'), field('phi')
        D = float(np.ravel(group.attrs['Dmax'])[0])
    theta, phi = np.arange(0.,181.,3.), np.arange(0.,361.,3.)
    power = abs(et)**2 + abs(ep)**2
    assert power.shape == (len(theta),len(phi)) and np.isfinite(power).all() and power.max()>0
    power /= power.max()
    t,p = np.meshgrid(np.deg2rad(theta),np.deg2rad(phi), indexing='ij')
    integral = np.trapezoid(np.trapezoid(power*np.sin(t),p[0],axis=1), t[:,0])
    dcheck = 10*np.log10(4*np.pi/integral)
    db = 10*np.log10(np.maximum(power,1e-12))
    peak = np.unravel_index(power.argmax(), power.shape)
    stats = dict(frequency_GHz=freq, peak_theta_deg=float(theta[peak[0]]),
                 peak_phi_deg=None if peak[0] in (0,len(theta)-1) else float(phi[peak[1]]), inward_dB=round(float(db[0,0]),4)+0.,
                 rear_dB=float(db[-1,0]), directivity_dBi=float(10*np.log10(D)),
                 integrated_dBi=float(dcheck))
    print(band, stats)
    assert abs(dcheck-stats['directivity_dBi']) < .15
    report[band]=stats
    np.savetxt(out/(band+'.csv'), np.stack([a.ravel() for a in
        [np.degrees(t), np.degrees(p), db, et.real,et.imag,ep.real,ep.imag]],axis=1),
        delimiter=',',fmt='%.9g',header='theta_deg,phi_deg,relative_dB,Et_re,Et_im,Ep_re,Ep_im',comments='')
    r = np.sqrt(power)
    xyz = [r*np.sin(t)*np.cos(p), r*np.sin(t)*np.sin(p), r*np.cos(t)]
    ax = fig.add_axes([.005+.49*k,.135,.5,.715],projection='3d',facecolor=bg)
    ax.set_axis_off()
    ax.set_box_aspect((1,1,1),zoom=1.32)
    ax.view_init(elev=17,azim=-55)
    ax.set_proj_type('ortho')
    ax.auto_scale_xyz([-1,1],[-1,1],[-1,1])
    ax.plot_surface(*xyz, rstride=1,cstride=1,facecolors=cmap(norm(db)),
                    linewidth=0,antialiased=False,shade=False)
    for i, label in enumerate(['X','Y','+Z  inward']):
        vec = np.eye(3)[i]
        ax.plot(*np.outer(vec,[-1.03,1.08]),color=sub,lw=.8,alpha=.72)
        ax.text(*(vec*1.16),label,color=fg,fontsize=10,ha='center')
    x0 = .255+.49*k
    fig.text(x0,.81,f'{freq:.2f} GHz   /   {name}',color=fg,ha='center',fontsize=15,weight='bold')
    fig.text(x0,.198,f'Peak {stats["peak_theta_deg"]:.0f}° from inward   ·   On axis {stats["inward_dB"]:.1f} dB',
             color=fg,ha='center',fontsize=12)
    interactive.add_trace(go.Surface(x=xyz[0],y=xyz[1],z=xyz[2],surfacecolor=db,
        customdata=np.stack([np.degrees(t),np.degrees(p)],axis=-1), colorscale='Turbo',
        cmin=-20,cmax=0,showscale=(k==1),colorbar=dict(title='dB',len=.64),
        lighting=dict(ambient=.95,diffuse=.2,specular=.03),
        hovertemplate='θ %{customdata[0]:.0f}° · φ %{customdata[1]:.0f}°<br>%{surfacecolor:.2f} dB<extra></extra>'),1,k+1)
    def axis(title):
        return dict(title=title,range=[-1.05,1.05],tickvals=[-1,0,1],gridcolor='#35506a',
                    showbackground=False,zerolinecolor='#94afc9')
    interactive.update_scenes(xaxis=axis('X · tangent'),yaxis=axis('Y · up'),zaxis=axis('Z · inward'),
        aspectmode='cube',camera=dict(eye=dict(x=1.2,y=-1.65,z=.77)),row=1,col=k+1)
(out/'metrics.json').write_text(json.dumps(report,indent=2))
fig.text(.5,.925,'A16   /   Single transmitting tile',color=fg,fontsize=22,ha='center',weight='bold')
fig.text(.5,.875,'16 × 8 geometry     •     Isolated element     •     H feed     •     openEMS far field',color=sub,ha='center',fontsize=12)
cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm,cmap=cmap),cax=fig.add_axes([.29,.115,.42,.019]),
                  orientation='horizontal',ticks=[-20,-15,-10,-6,-3,0])
cb.ax.tick_params(colors=fg)
cb.outline.set_visible(False)
fig.text(.5,.04,'Color = dB relative to each peak     •     Radius = normalized field magnitude     •     X tangent, Y vertical',ha='center',color=sub,fontsize=11)
fig.savefig(out/'pattern.png',dpi=165)
interactive.update_layout(paper_bgcolor=bg,font=dict(color=fg),
    title='A16  /  One isolated tile · H feed<br><sup>Drag to rotate. Radius shows relative field magnitude. Color shows dB from each peak. θ is measured from +Z.</sup>',
    margin=dict(l=12,r=22,t=112,b=12))
interactive.write_html(out/'rotate.html',include_plotlyjs=True,config={'displaylogo':False})
