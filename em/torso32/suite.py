"""Restartable successive approximations to the 32x8 field matrix.

Run on the machine with openEMS installed. Default is a plan only. Use --run
to start the selected simulations. Completed columns in runs/ are retained.
"""
from pathlib import Path
import argparse,os,time,shutil
from sweep import solve,base
from collect import collect

def order():
    # Sample all 8 rows first. Then fill angular gaps by bit reversal.
    return [(4+i)%8*32+(int(f'{s:05b}'[::-1],2)+4*i)%32 for s in range(32) for i in range(8)]

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--run',action='store_true')
    ap.add_argument('--count',type=int,choices=range(1,257),default=256,metavar='1..256')
    ap.add_argument('--band',choices=['low','high','both'],default='both')
    ap.add_argument('--pol',choices=['H','V','both'],default='both')
    ap.add_argument('--reference',action='store_true')
    args=ap.parse_args()
    os.chdir(base)
    if os.name=='nt':os.environ['PATH']=r'C:\opt\openEMS'+os.pathsep+os.environ['PATH']
    root=base/'runs'
    assert sorted(order())==list(range(256))
    jobs=[(band,tx,pol,empty) for band in (['low','high'] if args.band=='both' else [args.band])
          for tx in order()[:args.count] for pol in ('HV' if args.pol=='both' else args.pol)
          for empty in ([False,True] if args.reference else [False])]
    todo=[j for j in jobs if not (root/(j[0]+'_'+str(j[1])+j[2]+('_empty' if j[3] else '_torso'))/'field.npz').exists()]
    print(len(jobs),'cases,',len(todo),'pending',flush=True)
    if not args.run:return
    for i,j in enumerate(todo):
        if shutil.disk_usage(base).free<2*1024**3:raise RuntimeError('Insufficient disk headroom')
        print(time.ctime(),i+1,len(todo),j,flush=True)
        solve(root,*j,steps=0)
    for band in ['low','high']:collect(root,band)
if __name__=='__main__':main()
