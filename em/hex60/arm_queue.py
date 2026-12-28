"""Finite three-scene run. Child processes write logs independently of the SSH client."""
from pathlib import Path
import subprocess,sys,datetime,os,zipfile
os.chdir(Path(__file__).resolve().parent)
def log(*msg):
    with open('queue.log','a') as f:print(datetime.datetime.now().isoformat(),*msg,file=f)
if __name__=='__main__':
    log('Started',sys.executable,os.getpid())
    for name in ['arm','empty','muscle']:
        result=Path(name+'_p128/column.npz')
        if result.exists():continue
        log('Starting',name)
        with open(name+'.log','x') as stream:
            rc=subprocess.call([sys.executable,'-u','a16_arm_fdtd.py',name],stdout=stream,stderr=subprocess.STDOUT)
        log(name,'return',rc)
        if rc or not result.exists():
            log('Halted, inspect',name+'.log')
            sys.exit(rc or 1)
    with zipfile.ZipFile('columns.zip','w',zipfile.ZIP_DEFLATED) as z:
        for path in [*Path('.').glob('*_p128/column.npz'),*Path('.').glob('*.log')]:
            z.write(path)
    log('Complete')
