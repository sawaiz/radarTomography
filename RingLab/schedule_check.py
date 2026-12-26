"""Map synthetic scattering coefficients to the real scan slots, without the analog front end."""
from pathlib import Path
import numpy as np,csv
root=Path(__file__).parent
d=np.load(root/'ideal_delta.npz')
for mode in ['Schedule','Reciprocal']:
 rows=list(csv.DictReader((root/'hardware'/'VNA32'/(mode+'.csv')).open()))
 z=d['delta']
 v=np.full((len(z),len(rows),4),np.nan+1j*np.nan,complex)
 m=np.zeros((32,32),int)
 for j,row in enumerate(rows):
  tx=int(row['TX'])-1
  for i in range(4):
   name=row[f'ADC{i}']
   if not name.startswith('J'):continue # two monitor voltages require a bridge model
   rx=int(name[1:])-1
   assert i==rx//8
   v[:,j,i]=z[:,rx,tx];m[rx,tx]+=1
 if mode=='Reciprocal':m=m+m.T
 assert np.array_equal(m,1-np.eye(32))
 print(mode,v.shape,'all off-diagonal entries accounted for')
