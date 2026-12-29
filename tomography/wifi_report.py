from wifi_human import *
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import json,base64,io
labels=['Regular','Randomized','Optimized sparse','Spiral','2× randomized','2× regular']
methods={**dict(zip(cases,['2.4 GHz • 11 channels','5 GHz • 9 channels','All 20 • equal','All 20 • coherent','All 20 • 50/50 bands','Channels 6 + 36','5 GHz • 20 dB less leakage','5 GHz • range compensation','All 20 • simulated mismatch','5 GHz • simulated mismatch','Channels 36–48','Channels 36 + 165','All 20 • 85% high band','5 GHz • coherent'])),**{f'ch{c}':f'Ch {c} • {f:.3f} GHz' for c,f in zip(ch,freq) if c},'24GHz':'24 GHz • separate control'}
def key(name,z,mode):return f'{name}_{z}_{mode}'
stats={};pics={}
def encode(img):
    buf=io.BytesIO()
    Image.fromarray(img).resize((124,180)).save(buf,format='PNG',compress_level=2)
    return base64.b64encode(buf.getvalue()).decode()
def normalize(p):return np.flipud(np.clip((m.db(p/np.percentile(p,99.95))+20)/20,0,1))
def report():
    prior=np.genfromtxt(m.out/'summary.csv',delimiter=',',names=True,dtype=None,encoding='utf8')
    errors=[]
    rows=[]
    for name in alllayouts:
        for z in m.ranges:
            with (cache/f'{name}_{z}.csv').open() as file:
                trials=list(csv.reader(file))
                assert len(trials)==len(methods)*5
                rows.extend(trials)
            with np.load(cache/f'{name}_{z}.npz') as power:
                assert set(power.files)==set(methods)
                for mode in methods:
                    k=key(name,z,mode)
                    rr=[r for r in trials if r[2]==mode]
                    a,c=np.array([r[5:] for r in rr],float).T
                    stats[k]=[round(v,5) for v in [a.mean(),a.std(ddof=1),c.mean()]]
                    p=power[mode]
                    assert p.shape==mask.shape and np.isfinite(p).all()
                    pics[k]=encode((255*normalize(p)).astype('uint8'))
                    if name=='regular' and mode in ('ch6','ch36','24GHz'):
                        f={'ch6':2.437,'ch36':5.18,'24GHz':24}[mode]
                        q=prior[(prior['side']==10)&(prior['GHz']==f)&(prior['m']==z)&(prior['case']=='combined')]
                        errors.append(abs(q['mean_AUC'][0]-a.mean()))
    print('max AUC deviation vs prior',max(errors));assert max(errors)<.001
    with (out/'trials.csv').open('w') as file:
        w=csv.writer(file);w.writerow(['layout','m','method','rep','single_tone_width_cm','AUC','contrast_dB']);w.writerows(rows)
    with (out/'summary.csv').open('w') as file:
        w=csv.writer(file);w.writerow(['layout','m','method','AUC','sd','contrast_dB'])
        for k,v in stats.items():w.writerow([*k.split('_'),*v])
    pics['target']=encode(np.flipud(mask.astype('uint8')*255))
    html=Path('tomography/wifi_view.html').read_text()
    (out/'explore.html').write_text(html.replace('DATA_HERE',json.dumps([methods,dict(zip(alllayouts,labels)),stats,pics])))
def plate(columns,zs,title,dest):
    bg='#0a1827'
    fig,axes=plt.subplots(len(zs),len(columns),figsize=(len(columns)*1.85+.8,len(zs)*2.42+1.28),facecolor=bg)
    fig.subplots_adjust(top=1-.94/fig.get_figheight(),bottom=.42/fig.get_figheight(),left=.065,right=.995,hspace=.06,wspace=.015)
    for i,z in enumerate(zs):
        for j,(name,mode,label) in enumerate(columns):
            with np.load(cache/f'{name}_{z}.npz') as file:p=file[mode]
            a=axes[i,j];a.imshow(normalize(p),cmap='inferno',vmin=0,vmax=1)
            a.set(xticks=[],yticks=[])
            for spine in a.spines.values():spine.set_visible(False)
            if not i:a.set_title(label,color='white',size=10)
            if not j:a.set_ylabel(str(z)+' m',rotation=0,ha='right',va='center',color='white',labelpad=7)
            a.text(.04,.035,'%.3f'%stats[key(name,z,mode)][0],color='white',transform=a.transAxes,fontsize=9,bbox=dict(fc=bg,ec='none',alpha=.8,pad=2))
    fig.text(.03,1-.37/fig.get_figheight(),title,color='white',weight='bold',size=15)
    fig.text(.03,.14/fig.get_figheight(),'First trial   /   20 dB scale per image   /   Labels show mean silhouette AUC across five scenes',color='#b9d0e1',size=10)
    fig.savefig(out/dest,dpi=135);plt.close(fig)
if __name__=='__main__':
    report()
    plate([('regular','ch6','Ch 6 • 2.437'),('regular','ch36','Ch 36 • 5.18'),('regular','all','All 20 channels'),('regular','high','5 GHz fusion'),('wideRandom','high','2× span • 5 GHz')],m.ranges,'Wi-Fi imaging   /   100 sites, fixed energy, calibrated sequential transmission','compare.png')
    plate([(a,'all',b) for a,b in zip(layouts,labels)],[1,2,5,10],'All 20 Wi-Fi channels   /   equal aperture and power','layouts.png')
    fig,axs=plt.subplots(1,4,figsize=(11,2.7),facecolor='#0a1827',layout='constrained')
    for name,label,ax in zip(layouts,labels,axs):
        xy=np.loadtxt(out/(name+'.csv'),skiprows=1,delimiter=',')
        ax.scatter(*xy[:,:2].T,s=11,color='#55d4c8');ax.set_aspect('equal')
        ax.axis('off');ax.set_title(label,color='white')
    fig.savefig(out/'arrays.png',dpi=135)
