"""Coherent baseband sweep using quasi-static channel responses. 1 ns sampling."""
from .a16_chirp import folder,tx
from .a16_bones import dest,nodes
from .a16_bone_report import plt,muted
import numpy as np
from scipy.interpolate import CubicSpline
import csv,base64,json

modes={'fixed':(0,0),'up + up':(1,1),'down + down':(-1,-1),'up + fixed':(1,0),'up + down':(1,-1)}
t=np.arange(2001)
u=t/2000
rx=np.setdiff1d(np.arange(128),tx)
def sample(arr,slope,j):
    return CubicSpline(np.linspace(-1,1,65),arr[:,j],axis=0)(slope*(2*u-1))
def complex_baseband(B,slopes):
    return np.exp(-2j*np.pi*B*(t*t/4000-t/2)[:,None]*slopes)/np.sqrt(2)
def split(q,slope,g,signal):
    # Approximate smooth response versus tone by a fifth order polynomial.
    blocks=[g[:,j,None]*np.polynomial.legendre.legvander(d*(2*u-1),5 if d else 0)
            for j,d in enumerate(slope)]
    mat=np.hstack(blocks)
    rank=np.linalg.matrix_rank(mat)
    if rank<mat.shape[1]:return rank,mat.shape[1],None
    coef=np.linalg.lstsq(mat,signal,rcond=None)[0]
    fit=np.stack([m@x/g[:,j,None] for j,(m,x) in enumerate(zip(blocks,np.split(coef,[blocks[0].shape[1]])))],1)
    return rank,mat.shape[1],20*np.log10(np.linalg.norm((fit-q)[:,:,rx])/np.linalg.norm(q[:,:,rx]))

def encode(a):
    return base64.b64encode(np.ascontiguousarray(a).tobytes()).decode()

def generate():
    lines=[]
    rng=np.random.default_rng(16)
    payload=[]
    fig,ax=plt.subplots(2,4,figsize=(14,7.6))
    fig.subplots_adjust(left=.055,right=.963,top=.81,bottom=.15,hspace=.38,wspace=.21)
    fig.text(.055,.923,'Two transmitters   /   Counter-sweeping chirps',weight='bold',size=22)
    fig.text(.055,.862,'TX 48 + 52    •    H polarization    •    2 µs sweep    •    Interference relative to incoherent illumination',color=muted,size=13)
    for b in (0,1):
        a=dict(np.load(folder/f'band{b}.npz'))
        freq=a['f_GHz']
        B=np.ptp(freq)
        plane=a['plane']
        x=a['x_mm']
        mask=np.hypot(*np.meshgrid(x,x))>145
        h=a['through'][:,:2,:128]
        s=a['scatter'][:,:2,:128]
        d=a['empty'][:,:2,:128]
        payload.append({k:encode(a[k].astype('<c8')) for k in ('through','scatter','empty','plane')})
        iq={}
        noise=(rng.normal(size=(len(t),128))+1j*rng.normal(size=(len(t),128)))*np.sqrt(np.mean(abs(d[:,:,rx])**2)/2)*10**(-50/20)
        for mode,slopes in modes.items():
            g=complex_baseband(B,slopes)
            q=np.stack([sample(h+s,k,j) for j,k in enumerate(slopes)],1)
            y=(g[:,:,None]*q).sum(1)
            incident=.5*(abs(q)**2).sum(1)
            ratios=(abs(y[:,rx])**2/np.maximum(incident[:,rx],1e-26))
            rank,ncol,err=split(q,slopes,g,y+noise)
            corr=abs(np.vdot(g[:,0],g[:,1]))*2/len(t)
            lines.append([b,mode,abs(slopes[0]-slopes[1])*B*500,corr,rank,ncol,err,
                          *np.percentile(10*np.log10(ratios+1e-14),[10,50,90])])
            iq[mode]=y[:,rx].astype('F')
            if mode=='up + down':
                for col,idx in enumerate([0,317,1000]):
                    e=[sample_plane(plane,j,slopes[j],idx)*g[idx,j] for j in (0,1)]
                    norm=sum((abs(v)**2).sum(1) for v in e)
                    rel=10*np.log10((abs(e[0]+e[1])**2).sum(1)/np.maximum(norm,1e-30)+1e-15)
                    m=np.ma.masked_where(mask,rel.reshape(mask.shape))
                    ar=ax[b,col]
                    im=ar.imshow(m,extent=(-147.5,147.5,-147.5,147.5),origin='lower',cmap='RdBu_r',vmin=-3,vmax=3)
                    ar.set_title(f'{idx} ns   /   Δf {abs(2*u[idx]-1)*B*1000:.1f} MHz')
                    ar.set_xticks([]);ar.set_yticks([])
                    if col==0:ar.set_ylabel(['2.4 GHz','5.8 GHz'][b],fontsize=13)
                ar=ax[b,3]
                for r,col in zip([66,74],['#57d6dc','#f9b458']):
                    ar.plot(t,10*np.log10(abs(y[:,r])**2/np.maximum(incident[:,r],1e-26)+1e-14),lw=.7,c=col,label='RX '+str(r))
                ar.set_ylim(-12,4);ar.legend(frameon=False,fontsize=9,loc='lower right')
                ar.set_title('Receiver interference (dB)')
                ar.set_xlabel('Time (ns)')
                ar.grid(alpha=.12)
        np.savez_compressed(folder/f'ideal_HH_{b}.npz',time_ns=t,receiver=rx,**iq)
    cb=fig.colorbar(im,cax=fig.add_axes([.09,.095,.47,.018]),orientation='horizontal')
    cb.set_label('Cancellation     ←     0 dB     →     Reinforcement     •     Display clipped to ±3 dB')
    fig.text(.64,.082,'290 mm diameter slice at the TX row',color=muted)
    fig.savefig(folder/'chirps.png',dpi=150)
    with open(folder/'comparison.csv','w') as stream:
        writer=csv.writer(stream)
        writer.writerow(['band','mode','max_beat_MHz','code_correlation','rank','columns','channel_fit_error_dB','p10_dB','median_dB','p90_dB'])
        writer.writerows(lines)
    return payload

def sample_plane(plane,j,k,i):
    ix=32+32*k*(2*u[i]-1)
    lo=min(int(ix),63)
    return plane[lo,j]*(lo+1-ix)+plane[lo+1,j]*(ix-lo)

if __name__=='__main__':
    payload=generate()
    md=dest/'multi'
    groups={}
    for n in [1,2,4,8]:
        a=np.load(md/f'tx{n}.npz')
        groups[n]={k:encode(a[k][:,[48,176],:].astype('<c8' if k!='incoherent_power' else '<f4'))
                   for k in ['transmitted','scatter','received','empty','incoherent_power']}
    page=__import__('pathlib').Path(__file__).with_name('a16_receiver.html').read_text()
    (dest/'receiver.html').write_text(page.replace('SWEEP_DATA',json.dumps(payload)).replace('GROUP_DATA',json.dumps(groups)))
