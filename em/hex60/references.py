from pathlib import Path
import os,subprocess,sys
os.chdir(Path(__file__).resolve().parent)
for scene in ['empty','muscle']:
    if Path(scene+'_p128/column.npz').exists():continue
    with open(scene+'.log','x') as stream:
        rc=subprocess.call([sys.executable,'-u','a16_arm_fdtd.py',scene],stdout=stream,stderr=subprocess.STDOUT)
    if rc:sys.exit(rc)
