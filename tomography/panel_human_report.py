from panel_human import *
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image
import json,io,base64
def plots():
    stats={};pictures={}
    with (out/'summary.csv').open('w') as file:
        wr=csv.writer(file)
        wr.writerow('side,GHz,m,case,FWHM_cm,mean_AUC,sd_AUC,mean_contrast_dB,mean_echo_dBm,mean_residual_dBm_nominal'.split(','))
        for n in [10,20]:
            raw=np.genfromtxt(out/f'trials{n}.csv',delimiter=',',names=True,dtype=None,encoding='utf8')
            assert len(raw)==(1500 if n==10 else 150)
            for z in (ranges if n==10 else [2]):
                for f in bands:
                    ims=np.load(cache/f'{n}_{f}_{z}.npz')['power']
                    assert np.isfinite(ims).all()
                    for c,im in zip(cases,ims):
                        r=raw[(raw['GHz']==f)&(raw['distance_m']==z)&(raw['case']==c)]
                        k=f'{n}_{z}_{f}_{c}'
                        stats[k]=[round(a,4) for a in (r['FWHM_cm'][0],r['AUC'].mean(),r['AUC'].std(ddof=1),r['contrast_dB'].mean(),r['echo_dBm'].mean(),r['residual_leak_dBm'].mean())]
                        wr.writerow([n,f,z,c,*stats[k]])
                        p=gaussian_filter(im,.02/step)
                        pictures[k]=np.flipud(np.clip((db(p/np.percentile(p,99.95))+20)/20,0,1))
    bg='#0b1827'
    def plate(rows,name,title):
        fig,ax=plt.subplots(len(rows),5,figsize=(10.4,len(rows)*2.45+1.35),facecolor=bg)
        fig.subplots_adjust(top=1-.92/fig.get_figheight(),bottom=.46/fig.get_figheight(),left=.131,right=.99,hspace=.09,wspace=.02)
        for i,(n,z,c,row) in enumerate(rows):
            for j,f in enumerate(bands):
                a=ax[i,j]
                k=f'{n}_{z}_{f}_{c}'
                a.imshow(pictures[k],vmin=0,vmax=1,cmap='inferno')
                a.set(xticks=[],yticks=[])
                for spine in a.spines.values():spine.set_visible(False)
                if i==0:a.set_title(f'{f} GHz',color='white',size=12)
                if j==0:a.set_ylabel(row,rotation=0,ha='right',va='center',labelpad=14,color='white',size=12)
                a.text(.05,.035,'%.2f'%stats[k][1],color='white',transform=a.transAxes,fontsize=9,bbox=dict(fc=bg,ec='none',alpha=.8,pad=2))
        fig.text(.037,1-.36/fig.get_figheight(),title,color='white',size=16,weight='bold')
        fig.text(.037,.15/fig.get_figheight(),'First trial   /   20 dB scale per image   /   2 cm smoothing   /   Number shows mean silhouette AUC (0.50 = chance)',color='#c5d9e9',size=10)
        fig.savefig(out/name,dpi=130);plt.close(fig)
    plate([(10,z,'combined',f'{z} m') for z in ranges],'human.png','Human reconstruction   /   100 sites, 10° phase error and residual leakage')
    plate([(10,2,'combined','100 sites'),(20,2,'combined','400 sites')],'density.png','Changing the sampling density   /   2 m, same aperture and transmit energy')
    plate([(10,10,c,t) for c,t in zip(['clean','phase10','combined','better'],['Ideal','10° + noise','+ leakage','20 dB less\nleakage'])],'leakage.png','What limits the image at 10 m?   /   100 sites')
    pics={}
    for k,v in {**pictures,'target':np.flipud(mask.astype(float))}.items():
        buf=io.BytesIO()
        Image.fromarray((v*255).astype('uint8')).save(buf,format='PNG')
        pics[k]=base64.b64encode(buf.getvalue()).decode()
    html=Path('tomography/panel_human.html').read_text()
    (out/'explore.html').write_text(html.replace('STATS_DATA',json.dumps(stats)).replace('PICTURE_DATA',json.dumps(pics)))
if __name__=='__main__':plots()
