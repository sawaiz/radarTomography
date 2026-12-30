import json,tempfile,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from supermini_pattern import measure

with tempfile.TemporaryDirectory() as folder:
    root=Path(folder)
    for a in range(0,360,15):
        path=root/f'{a:03d}'
        path.mkdir()
        slots=[]
        for tx in 'ABCD':
            cap={}
            for rx in 'ABCD':
                if rx==tx:continue
                level=ord(rx)-65+2*(ord(tx)-65)
                if 'A' in (tx,rx):
                    k='BCD'.index(rx if tx=='A' else tx)
                    level+=4*np.cos(np.deg2rad(120*k-a))
                cap[rx]=dict(magnitude_adc=10**(level/20))
            slots.append(dict(tx=tx,ok=True,captures=cap))
        report=dict(slots=slots*3,boards={k:k for k in 'ABCD'},gain=42,center_mhz=2412,rate_msps=40,complete=True)
        (path/'session.json').write_text(json.dumps(report))
    table=measure(root,'A',15)
    assert len(table)==48
    for _,_,angle,db,spread,_ in table:
        np.testing.assert_allclose(db,4*np.cos(np.deg2rad(angle))-4,atol=1e-10)
        assert spread<1e-9
    print('Synthetic four-board angular sweep passed')
