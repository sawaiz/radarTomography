from ring32_inverse import *
def run():
    with (out/'inverse_null.csv').open('w') as file:
        w=csv.writer(file);w.writerow(['row','removed','change_in_updates_percent','correlation_of_updates'])
        for row,key in [(22,'lungs'),(9,'femurs'),(18,'liver'),(29,'white_matter')]:
            inverse(row,2,np.load(work/f'null_{key}_2.437.npy'),'_null')
            maps=[]
            for tag in ('','_null'):
                v=np.load(work/f'inv_{row}_2{tag}.npz')
                inside=distance_transform_edt(v['first']>1)*2.5>24
                maps.append((v['last']-v['first'])[inside])
            w.writerow([row,key,100*np.linalg.norm(maps[0]-maps[1])/np.linalg.norm(maps[0]),np.corrcoef(*maps)[0,1]])
            file.flush()
if __name__=='__main__':run()
