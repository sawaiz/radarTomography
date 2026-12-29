from ring32_controls import *
def verify():
    arr=table()
    assert max(abs(arr[2.437][i].real-v) for i,v in [(88,38.018),(47,10.824),(74,52.742),(66,20.484)])<.01
    for f,e in arr.items():
        assert np.all((1<=e.real)&(e.real<100)) and np.all(e.imag>=0)
    row=22;f=2.437
    with (out/'mesh.csv').open('w') as h:
        w=csv.writer(h);w.writerow(['dx_mm','change_vs_finer_mesh_dB','lungs_vs_scatter_dB','lungs_vs_repeat_dB'])
        old=None
        for dx in [2.5,1.75,1.25]:
            s=fields(row,f,dx)
            null=fields(row,f,dx,lambda x,y,a:removed(x,y,a,'lungs'))
            m=masks(row)[2]
            db=lambda v:20*np.log10(np.linalg.norm(v[m])/np.linalg.norm(s[m]))
            iq,g=acquire(s,row,f)
            rep,_=acquire(s,row,f,1)
            assert np.linalg.norm((iq-g-s)[m])<.5*np.linalg.norm(s[m])
            w.writerow([dx,db(s-old) if old is not None else '',db(s-null),db(s-null)-db(iq-rep)])
            h.flush();old=s
    with (out/'localization.csv').open('w') as h:
        w=csv.writer(h);w.writerow(['change','perfect_difference_auc','noisy_difference_auc','repeat_only_auc'])
        for row,name in checks:
            v=np.load(work/f'diagnostic_{name}.npz')
            w.writerow([name,*[auc(v[k],v['mask']) for k in ('clean','noisy','repeat')]])
if __name__=='__main__':verify()
