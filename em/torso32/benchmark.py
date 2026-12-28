"""Run one H drive on the torso, a matching empty scan and a high-band timing sample."""
import os,datetime,sys,subprocess
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
os.environ['PATH']=r'C:\opt\openEMS'+os.pathsep+os.environ['PATH'] if os.name=='nt' else os.environ['PATH']
with open('benchmark.log','a',buffering=1) as log:
    for args in [[],['--empty'],['--band','high','--steps','256','--output','timing']]:
        print(datetime.datetime.now(),args,file=log)
        rc=subprocess.call([sys.executable,'-u','sweep.py',*args],stdout=log,stderr=subprocess.STDOUT)
        if rc:sys.exit(rc)
    print('Complete',datetime.datetime.now(),file=log)
