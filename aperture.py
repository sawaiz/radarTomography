from quick import *
with (out/'aperture.csv').open('w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['heights','target_z_mm','axis','width_mm','first_split_mm','outer_max_dB'])
    data={}
    for zs in [[0],Z]:
        for height in [0,100,200,300,400,500]:
            for ax in [0,2]:
                tones=F if height==0 else np.array([2.442e9])
                u,g=gram(32,800,ax,zs,tones,center=(0,0,height))
                row=[len(zs),height,'xz'[ax//2],*metrics(u,g)]
                print(row,flush=True)
                w.writerow(row);f.flush()
                data[f'{len(zs)}_{height}_{ax}']=g
    np.savez_compressed(out/'aperture.npz',u_mm=u,**data)
scan(32,800)
