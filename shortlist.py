"""Square cavity prior and exact on-axis inter-module scalar point response."""
import csv
from screen import OUT, np, square, reflection, db, F, H, ER, C

def save(name,header,rows):
    with (OUT/name).open('w',newline='') as file:
        w=csv.writer(file)
        w.writerow(header.split())
        w.writerows(rows)

def squares():
    side,r=np.meshgrid(np.arange(275,316)/10,np.arange(35,86)/10)
    f=square(side)
    scores=[]
    for q in (25,30,35):
        edge=2*q*H*1e-3/(2*np.pi*f*1e6*8.8541878128e-12*ER*(side*1e-3)**2)
        resistance=edge*np.sin(np.pi*r/side)**2
        scores.append(db(reflection(F,f[...,None],q,resistance[...,None],.97,.35)).max(axis=-1))
    rows=sorted(zip(np.max(scores,axis=0).flat,side.flat,r.flat,*[s.flat for s in scores]))
    save('square.csv','worst_dB side_mm offset_mm q25_dB q30_dB q35_dB',rows)
    print(rows[0])

def widths(pitches,z):
    # At the center every module has identical path lengths. Sum complex
    # responses over 16 height pairs per pose, then average poses and tones.
    y=pitches[:,None,None]*np.arange(-1.5,2)+z[:,None]
    ref=np.hypot(400,y)
    def power(u):
        dr=np.hypot(400,y-u[:,None,None])-ref
        paths=dr[...,None]+dr[...,None,:]
        # Analytic uniform 81-tone average (Dirichlet kernel).
        t=paths/C
        return abs((np.exp(-2j*np.pi*2440*t)*np.sinc(81*t)/np.sinc(t)).mean(axis=(1,2,3)))**2
    lo=np.zeros_like(pitches)
    hi=lo+150
    for _ in range(20):
        mid=(lo+hi)/2
        inner=power(mid)>.5
        lo=np.where(inner,mid,lo)
        hi=np.where(inner,hi,mid)
    return lo+hi

if __name__=='__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    squares()
    p=np.arange(500,691)/10
    rows=list(zip(p,125-1.5*p-33.3/2,widths(p,np.array([0.])),widths(p,np.arange(-300.,301.,20))))
    save('pitch.csv','pitch_mm end_margin_mm fixed_FWHM_mm translated_FWHM_mm',rows)
    print(rows[114],min((x for x in rows if x[1]>=5),key=lambda x:x[2]))
