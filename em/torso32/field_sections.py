"""Repeat selected fields locally with axial and vertical frequency-domain dumps."""
from pathlib import Path
import subprocess
from xml.etree.ElementTree import parse
from sweep import setup, tag, box

CASES = [(128,'H',True), (128,'H',False), (124,'V',False), (216,'H',False)]
work = Path('build/torso_sections')
def run(tx,pol,empty):
    path=work/f'{tx}{pol}_{int(empty)}'
    path.mkdir(parents=True,exist_ok=True)
    nodes,_=setup(path,'low',tx,pol,empty,1200)
    doc=parse(path/'geometry.xml')
    props=doc.find('.//Properties')
    for probe in list(props.findall('ProbeBox')):
        props.remove(probe)
    for name,axis in [('axial',2),('vertical',int(abs(nodes[tx,0])>abs(nodes[tx,1])))]:
        d=tag(props,'DumpBox',Name=name,DumpType=10,DumpMode=1,FileType=1)
        tag(d,'FD_Samples').text='2437000000'
        a=[-360,-360,-204];b=[360,360,204]
        a[axis]=b[axis]=0
        box(d,a,b,1)
    doc.write(path/'geometry.xml')
    with (path/'run.log').open('w') as out:
        subprocess.run(['openEMS','geometry.xml','--numThreads=4'],cwd=path,stdout=out,stderr=subprocess.STDOUT,check=True)
    assert (path/'axial.h5').is_file()
if __name__=='__main__':
    for args in CASES:
        run(*args)
