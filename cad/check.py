"""Cross-check saved KiCad 10 and SolidCraft geometry with project parameters."""
from pathlib import Path
import json,re,zipfile
p=Path(__file__).parent
cfg=json.loads((p/'parameters.json').read_text())
with zipfile.ZipFile(p/'RingLab.solidcraft') as z:
    model=json.loads(z.read('document.json'))
params={x['name']:float(x['expr'].split()[0]) for x in model['params']}
for key,name in [('Disk','disk_mm'),('Pitch','pitch_mm'),('Feed','feed_mm'),('Probe','probe_drill_mm')]:
    assert params[key]==cfg[name]
assert params['Radius']*2==cfg['ring_diameter_mm']
assert int(model['features'][-1]['pattern']['count'])==cfg['modules']
cuts=[f for f in model['features'] if f['name'].startswith('Feed ')]
assert len(cuts)==8
masked=(p/'C3-active.kicad_pcb').read_text()
exposed=(p/'C3-exposed.kicad_pcb').read_text()
assert exposed.count('(layers "F.Cu" "F.Mask")')==4
assert masked==exposed.replace('(layers "F.Cu" "F.Mask")','(layers "F.Cu")')
def near(a,b):
    assert abs(float(a)-b)<.000003,(a,b)
for j in range(4):
    block,=[b for b in masked.split('(footprint ') if f'"Reference" "AE{j+1}"' in b]
    x,y=re.search(r'\(at ([\d.]+) ([\d.]+)\)',block).groups()
    near(x,100)
    near(y,150+(1.5-j)*params['Pitch'])
    disk,=re.findall(r'smd circle\s+\(at 0 0\)\s+\(size ([\d.]+) ',block)
    near(disk,params['Disk'])
    probes=re.findall(r'thru_hole circle\s+\(at ([\d.]+) ([\d.]+)\)\s+\(size [^)]+\)\s+\(drill ([\d.]+)\)',block)
    assert len(probes)==2,probes
    for i,(x,y,drill) in enumerate(sorted(probes,reverse=True)):
        near(drill,params['Probe'])
        near(x,(1-i)*params['Feed'])
        near(y,i*params['Feed'])
        cut=cuts[j*2+i]
        assert cut['participants']==['PCB',f'Patch {j+1}']
        assert cut['base']==[0 if i else 'Feed','Radius-0.1',f'Pitch * {j-1.5}'+(' - Feed' if i else '')]
        assert cut['radius']=='(Probe) / 2' and not cut['suppressed']
print('Two finishes, four patches, eight probes, ring diameter and module count agree.')
