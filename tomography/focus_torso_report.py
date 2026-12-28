"""Generate chest figures and materials for the combined viewer."""
from .focus_torso import out,coords,names,database,anatomy
from .a16_bone_report import plt,muted
from matplotlib.colors import ListedColormap
import numpy as np
import csv
colors=['#070d1d','#fdc78b','#cc9d52','#c05154','#347e9f','#af355d','#ff686f','#f4e3bf','#a89b91','#9587bb','#e594bb','#5aceda','#b58466','#933d35','#648b79','#ce7d7a','#954874']
def render():
    a=dict(np.load(out/'torso.npz'))
    raw=a['labels']
    fig,ax=plt.subplots(2,5,figsize=(15,7.6))
    fig.subplots_adjust(left=.038,right=.978,wspace=.065,hspace=.075,top=.80,bottom=.15)
    fig.text(.04,.925,'32 × 8    /    Thorax with 16 tissue classes',fontsize=22,weight='bold')
    fig.text(.04,.861,'Large ring    •    Synthetic transmission loss    •    Top view at z = 0 mm and front view at y = 0 mm',color=muted,fontsize=13)
    for k,(field,title) in enumerate(zip(['labels','low','high','both','both_uniform'],['Material reference','2.4 GHz','5.8 GHz','Both bands','Simplified interior¹'])):
        v=a[field]
        for j in [0,1]:
            q=ax[j,k]
            m=v[:,:,v.shape[2]//2].T if j==0 else v[:,v.shape[1]//2,:].T
            opts=dict(cmap=ListedColormap(colors),vmin=-.5,vmax=len(colors)-.5) if k==0 else dict(cmap='inferno',vmin=0,vmax=1)
            dx=2 if k==0 else 10
            extent=np.array([-m.shape[1],m.shape[1],-m.shape[0],m.shape[0]])*dx/2
            im=q.imshow(m,origin='lower',extent=extent,interpolation='nearest',**opts)
            q.set_xlim(-180,180);q.set_ylim(-130 if j==0 else -165,130 if j==0 else 165)
            q.set_xticks([]);q.set_yticks([])
            if not j:q.set_title(title,size=13)
    cb=fig.colorbar(im,cax=fig.add_axes([.29,.108,.41,.018]),orientation='horizontal')
    cb.ax.tick_params(labelsize=9)
    fig.text(.5,.041,'Fitted attenuation relative to muscle.    ¹ The control retains skin and fat, with deeper tissues replaced by muscle.',ha='center',color=muted,fontsize=11)
    fig.savefig(out/'chest.png',dpi=145);plt.close(fig)
    v=a['coarse']
    mask=abs(coords[...,2])<=150
    with open(out/'regions.csv','w') as stream:
        writer=csv.writer(stream)
        writer.writerow(['label','voxel_count','2.4','5.8','both','control'])
        for i,name in enumerate(names[1:],1):
            m=(v==i)&mask
            if m.any():writer.writerow([name,m.sum(),*[np.mean(a[k][m]) for k in ['low','high','both','both_uniform']]])
    import json
    payload={'colors':colors,'names':names,'eps':database()[[2,8]].real.tolist()}
    payload['labels']=raw[::2,::2,::5].transpose(2,1,0).tolist()
    for k in ['low','high','both','both_uniform']:
        payload[k]=np.round(a[k].transpose(2,1,0),3).tolist()
    return payload
if __name__=='__main__':render()
