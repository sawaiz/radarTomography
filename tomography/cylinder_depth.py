"""Depth tests for the 100-site cylinder. No body prior in attenuation inversion."""
from blind_cylinder import *
from scipy.signal import find_peaks
import csv
def spheres():
    xy=cylinder()
    i,j,M,q,d=lines(xy)
    rng=np.random.default_rng(701)
    results=[]
    for diam in [.06,.12]:
        for gap in np.arange(0,.301,.03):
            passes=0
            for t in range(12):
                center=rng.uniform(-.09,.09,3)
                separation=diam+gap
                lo,hi=center[2]+np.array([-1,1])*separation/2
                # analytic segment chords for two balls
                chord=0
                for z in (lo,hi):
                    rel=np.r_[center[:2],z]-xy[i];direction=(xy[j]-xy[i])/d[:,None]
                    along=(direction*rel).sum(1)
                    r2=(rel*rel).sum(1)-along**2
                    chord+=2*np.sqrt(np.maximum(0,(diam/2)**2-r2))*((along>=0)&(along<=d))
                # Coherent direct attenuation plus an unmodelled 5% complex bypass field.
                transfer=np.exp((-100-5j*k[:,None])*chord)
                bypass=.05*np.exp(2j*np.pi*rng.random(transfer.shape))
                loss=np.clip(-np.log(np.median(abs(transfer+bypass),axis=0).clip(.001)),0,2.3)
                recon=invert(M,loss)
                # select the two largest 3D local maxima without specifying the pair location
                from scipy.ndimage import maximum_filter
                peaks=np.flatnonzero((recon==maximum_filter(recon,3))&(recon>0))
                pick=peaks[np.argsort(recon.ravel()[peaks])[-2:]]
                if len(pick)!=2:continue
                a,b=pick[np.argsort(points[pick,2])]
                if np.linalg.norm(points[a]-np.r_[center[:2],lo])>min(.06,separation*.45) or np.linalg.norm(points[b]-np.r_[center[:2],hi])>min(.06,separation*.45):continue
                path=np.linspace(np.unravel_index(a,shape),np.unravel_index(b,shape),40)
                if map_coordinates(recon,path.T,order=1).min()<=.5*min(recon.ravel()[a],recon.ravel()[b]):passes+=1
            results.append([diam,gap,separation,passes,12])
    np.savetxt(out/'cylinder_pairs.csv',results,delimiter=',',header='diameter_m,gap_m,centre_spacing_m,resolved,trials',comments='',fmt='%.4f')
def point():
    xy=cylinder()
    z=np.arange(-500,501)*.001
    r=cdist(np.c_[0*z,0*z,z],xy);r0=r[500]
    norm=np.sqrt((r**-2).sum(1)**2-(r**-4).sum(1))
    h=[]
    for w in k:
        a=np.exp(1j*w*(r-r0))/r/r0
        h.append((a.sum(1)**2-(a*a).sum(1))/(norm*norm[500]))
    p=abs(np.mean(h,axis=0))**2
    print('Ideal axial cylinder point width (mm)',np.where(p[500:]<.5)[0][0]-np.where(p[:500]<.5)[0][-1]+500-1)
    np.savetxt(out/'cylinder_psf.csv',np.c_[z,p],delimiter=',',header='offset_m,relative_power',comments='')
if __name__=='__main__':point();spheres()
