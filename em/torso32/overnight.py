"""One-shot restartable 2.4 GHz experiment, three matched states per TX."""
import sys,os,time,csv,json,shutil
import numpy as np
from sweep import solve,base
from suite import order
from analyze_overnight import read_case, match_windows, summarize
def run():
    os.chdir(base)
    if os.name=='nt':os.environ['PATH']=r'C:\opt\openEMS'+os.pathsep+os.environ['PATH']
    root=base/'runs'
    jobs=[(i,p) for i in order()[:64] for p in 'HV']
    for index,(tx,pol) in enumerate(jobs):
        paths=[]
        for state in ['torso','insert','empty']:
            if shutil.disk_usage(base).free<3*1024**3:raise RuntimeError('Less than 3 GiB disk space free')
            print(time.ctime(),index+1,len(jobs),tx,pol,state,flush=True)
            solve(root,'low',tx,pol,state=='empty',0,insert=state=='insert',wifi=True)
            paths.append(root/f'low_{tx}{pol}_{state}')
        data=[read_case(p) for p in paths]
        for x in data:
            assert x['iq'].shape==(13,255,2) and np.isfinite(x['iq']).all()
            assert np.array_equal(x['nodes_mm'],data[0]['nodes_mm'])
        n,lengths=match_windows(data)
        a,b,e=[x['iq'] for x in data]
        assert np.linalg.norm(a-e)>0
        diff=20*np.log10(max(1e-30,np.linalg.norm(b-a)/np.linalg.norm(a-e)))
        record=dict(done=index+1,total=len(jobs),tx=tx,pol=pol,
            common_samples=n,original_samples=lengths,
            elapsed_s=[float(x['elapsed']) for x in data],change_vs_scatter_dB=diff,
            decay_reached=[x['decay'] for x in data])
        print(json.dumps(record),flush=True)
        (base/'progress.tmp').write_text(json.dumps(record,indent=2))
        os.replace(base/'progress.tmp',base/'progress.json')
    summarize(base)
    print('Completed all matched runs',time.ctime(),flush=True)
if __name__=='__main__':
    with open(base/'overnight.log','a',buffering=1) as stream:
        sys.stdout=sys.stderr=stream
        try:run()
        except Exception:
            import traceback
            traceback.print_exc()
            raise
