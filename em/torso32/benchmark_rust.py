"""Run identical, fixed-step torso XML through the two solver binaries, sequentially."""
from pathlib import Path
import json,os,subprocess,time,sys
from xml.etree.ElementTree import parse
from sweep import setup,tag,box

work=Path('build/rust_ems').resolve()
out=Path('results/tomography/solver_check')
states=['empty','torso','insert']
def generate(state):
    path=work/state
    path.mkdir(exist_ok=True,parents=True)
    setup(path,'low',128,'H',state=='empty',900,insert=state=='insert')
    p=path/'geometry.xml'
    doc=parse(p)
    doc.find('FDTD').set('endCriteria','1e-12')
    dump=tag(doc.find('.//Properties'),'DumpBox',Name='axial',DumpType=10,DumpMode=1,FileType=1)
    tag(dump,'FD_Samples').text='2437000000'
    box(dump,[-360,-360,0],[360,360,0])
    doc.write(p)
    return p
def run(state,solver):
    xml=work/state/'geometry.xml'
    if not xml.exists():xml=generate(state)
    path=work/state/solver
    path.mkdir(exist_ok=True)
    env=os.environ.copy()
    binary='openEMS' if solver=='openEMS' else str(Path(os.environ.get('EMS_BIN',work/'target/release/ems')).resolve())
    if solver=='openEMS' and Path('build/a16lib').is_dir():
        env['DYLD_LIBRARY_PATH']=str(Path('build/a16lib').resolve())
    print('Running',state,solver,flush=True)
    with (path/'run.log').open('w') as log:
        start=time.perf_counter()
        subprocess.run([binary,str(xml),'--numThreads=4'],cwd=path,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
        elapsed=time.perf_counter()-start
    (path/'elapsed.json').write_text(json.dumps(elapsed))
    print(state,solver,elapsed,flush=True)
if __name__=='__main__':
    out.mkdir(exist_ok=True,parents=True)
    if len(sys.argv)>1:
        for arg in sys.argv[1:]:
            run(*arg.split('/'))
    else:
        for state in states:
            generate(state)
            for solver in ['openEMS','ems']:run(state,solver)
