"""Blender 5 background renderer. Arguments after -- are case number and optional preview."""
import bpy, sys, math, itertools
import numpy as np
from mathutils import Vector
from pathlib import Path
from xml.etree.ElementTree import Element

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'em/torso32'))
from native import add_torso
folder=root/'results/tomography/phase_ring'
dest=folder/'reconstruction'
args=sys.argv[sys.argv.index('--')+1:]
case=int(args[0]); preview='preview' in args
tx,pol=[(128,'H'),(128,'H'),(124,'V'),(216,'H')][case]
raw=np.load(folder/'detector_snapshot.npz')
i=[''.join(k) for k in raw['keys']].index(str(tx)+pol)
empty,scatter,_=raw['fields'][i,:,6]
ref=np.sqrt(np.mean(np.sum(abs(empty)**2,axis=1)))
rx=np.linalg.norm(empty+scatter*(case!=0),axis=1)/ref
nodes=raw['nodes']/100
data=np.load(dest/'volume.npz')
v=data['fields'][case]/ref
wave=v[...,{128:1,124:2,216:0}[tx]].real*(1 if pol=='V' else -1)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES'
sc.cycles.samples=4 if preview else 16
sc.cycles.use_denoising=True
sc.cycles.max_bounces=3
sc.cycles.transparent_max_bounces=20
sc.render.resolution_x=1000 if preview else 2200
sc.render.resolution_y=625 if preview else 1375
sc.render.resolution_percentage=100
sc.view_settings.view_transform='AgX'
sc.world=bpy.data.worlds.new('Night')
sc.world.use_nodes=True
sc.world.node_tree.nodes.get('Background').inputs[0].default_value=(.004,.012,.026,1)
try:
    prefs=bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type='METAL';prefs.get_devices()
    if any(d.type=='METAL' for d in prefs.devices):
        for d in prefs.devices:d.use=d.type=='METAL'
        sc.cycles.device='GPU'
except Exception:pass

def material(name,rgb,opacity=1,glow=0,metal=0):
    m=bpy.data.materials.new(name);m.use_nodes=True
    tree=m.node_tree;bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*rgb,1)
    bs.inputs['Roughness'].default_value=.34
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Alpha'].default_value=opacity
    bs.inputs['Emission Color'].default_value=(*rgb,1)
    bs.inputs['Emission Strength'].default_value=glow
    return m

def mesh(name,verts,faces,mat):
    me=bpy.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update()
    o=bpy.data.objects.new(name,me);sc.collection.objects.link(o)
    me.materials.append(mat);return o
def bevel(o,w):
    b=o.modifiers.new('Edge highlights','BEVEL');b.width=w;b.segments=3
def cyl(name,r,h,z,mat,loc=(0,0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=128,radius=r,depth=h,location=(*loc,z))
    o=bpy.context.object;o.name=name;o.data.materials.append(mat);bevel(o,.016);return o
def arc(name,r,z,mat,a=-math.pi,b=math.pi,width=.009):
    p=np.linspace(a,b,145)
    c=bpy.data.curves.new(name,'CURVE');c.dimensions='3D';c.bevel_depth=width;c.bevel_resolution=3
    sp=c.splines.new('POLY');sp.points.add(len(p)-1)
    sp.points.foreach_set('co',np.c_[r*np.cos(p),r*np.sin(p),p*0+z,p*0+1].ravel())
    o=bpy.data.objects.new(name,c);sc.collection.objects.link(o);c.materials.append(mat);return o

def iso(a,level,mat):
    # Piecewise linear marching tetrahedra, skipping every cube touching the exclusion mask.
    shifts=np.array(list(itertools.product([0,1],repeat=3)))
    g=np.indices(np.array(a.shape)-1).reshape(3,-1).T
    ids=g[:,None,:]+shifts
    vals=a[tuple(ids.transpose(2,0,1))]
    good=(vals.min(1)<level)&(vals.max(1)>=level)
    ids=ids[good];vals=vals[good];tris=[]
    for tet in [(0,1,3,7),(0,3,2,7),(0,2,6,7),(0,6,4,7),(0,4,5,7),(0,5,1,7)]:
        u=vals[:,tet]-level
        codes=(u>=0)@np.array([1,2,4,8])
        for code in range(1,15):
            use=codes==code
            if not use.any():continue
            p=ids[use][:,tet];m=u[use]
            hi=[j for j in range(4) if code&(1<<j)]
            lo=[j for j in range(4) if j not in hi]
            def edge(i,j):
                t=m[:,i]/(m[:,i]-m[:,j])
                return p[:,i]+t[:,None]*(p[:,j]-p[:,i])
            points=[edge(i,j) for i in hi for j in lo]
            tris.append(np.stack(points[:3],axis=1))
            if len(points)==4:tris.append(np.stack([points[1],points[3],points[2]],axis=1))
    xyz=(np.concatenate(tris)-[34,34,19])*.1
    # Remove the near half above the horizontal cut. Leave the lower fronts in place.
    x,y,z=xyz.mean(1).T
    xyz=xyz[(z<cut)|((y*.89-x*.46)>.4)]
    verts,faces=np.unique(np.round(xyz.reshape(-1,3),5),axis=0,return_inverse=True)
    o=mesh(mat.name,verts.tolist(),faces.reshape(-1,3).tolist(),mat)
    import bmesh
    bm=bmesh.new();bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.0001)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(o.data);bm.free()
    for poly in o.data.polygons:poly.use_smooth=True

blue=material('Negative field',(.012,.38,.98),.62,.26,.18)
red=material('Positive field',(1,.105,.018),.64,.23,.16)
rim=material('Frame',(.10,.19,.29),1,0,.7)
lit=material('Edge light',(.025,.49,.73),1,1.0,.3)
dark=material('Base',(.018,.04,.074),1,0,.6)
shell=material('Outer tissue',(.63,.84,.94),.22,.04)
bone=material('Bone',(.95,.8,.54),.94)
lung=material('Lungs',(.08,.44,.48),.9,.08)
heart=material('Heart',(.84,.10,.13),.94)
blood=material('Vessels',(.45,.02,.055),1)
gold=material('TX',(1,.58,.008),1,2.4)
white=material('Receiver',(.42,.85,.98),1,1.3)
cut=[.25,.25,-.18,.55][case]
cyl('Base',3.69,.16,-2.29,dark)
cyl('Rim',3.68,.042,-2.198,rim)
cyl('Deck',3.56,.03,-2.165,dark)
arc('Base lighting',3.59,-2.165,lit,width=.014)
for r in (1,2,3):arc('Scale',r,-2.146,rim,width=.006)
if case:
    props=Element('Properties')
    add_torso(props,np.load(root/'em/torso32/materials.npz'),'low')
    for j,obj in enumerate(props):
        if j not in (1,4,5,6,7,9,13,15):continue
        for poly in obj.findall('.//LinPoly'):
            z=float(poly.get('Elevation'))/100
            z1=min(z+float(poly.get('Length'))/100,1.13 if j!=1 else .40)
            if z1<=z:continue
            xy=np.array([[float(q.get('X1')),float(q.get('X2'))] for q in poly])/100
            n=len(xy)
            verts=[(x,y,h) for h in (z,z1) for x,y in xy]
            faces=[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
            if j!=1:faces+=[tuple(reversed(range(n))),tuple(range(n,2*n))]
            o=mesh(obj.get('Name'),verts,faces,{1:shell,4:lung,5:heart,6:blood,13:heart,15:blood}.get(j,bone))
            if j!=1:bevel(o,.025)
for j in range(8):
    arc('Rear rail',3.47,nodes[j*32,2],rim,-.10,4.08,.018)
    arc('Receiver arc',3.47,nodes[j*32,2],lit,-.10,4.08,.003)
for j in range(32):
    a=j*math.pi/16
    if a<4.08:cyl('Spine',.022,4.12,-.10,rim,(3.49*math.cos(a),3.49*math.sin(a)))
def ball(name,point,r,mat):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=r,location=point)
    obj=bpy.context.object;obj.name=name;obj.data.materials.append(mat)
for j,p in enumerate(nodes):
    if j==tx:
        ball('Transmitter',p,.124,gold)
        o=arc('TX marker',.203,0,gold,width=.018)
        o.location=p;o.rotation_euler=Vector((.46,-.89,.65)).to_track_quat('Z','Y').to_euler()
    else:
        front=p[1]*.89-p[0]*.46< -1.8
        ball('RX %03d'%j,p,.022 if front else .049,white)
iso(wave,.52,red);iso(-wave,.52,blue)

def light(loc,energy,size,color):
    bpy.ops.object.light_add(type='AREA',location=loc)
    l=bpy.context.object;l.data.energy=energy;l.data.shape='DISK';l.data.size=size;l.data.color=color
    l.rotation_euler=(-Vector(loc)).to_track_quat('-Z','Y').to_euler()
light((4,-4,9),950,6,(.95,.97,1))
light((-5,1,5),760,4,(.45,.72,1))
light((2,6,3),670,5,(1,.72,.55))
camdata=bpy.data.cameras.new('Cutaway');cam=bpy.data.objects.new('View',camdata);sc.collection.objects.link(cam);sc.camera=cam
camdata.type='ORTHO';camdata.ortho_scale=14.15
camera_dir=Vector((.46,-.89,[.72,.72,1.13,.48][case])).normalized()
rot=(-camera_dir).to_track_quat('-Z','Y');cam.rotation_euler=rot.to_euler()
cam.location=camera_dir*18+rot@Vector((-1.90,-.16,0))
# Camera-space labels stay outside the field and use emission for consistent contrast.
def textmat(name,color):
    m=bpy.data.materials.new(name);m.use_nodes=True
    t=m.node_tree;node=t.nodes.new('ShaderNodeEmission');node.inputs[0].default_value=(*color,1)
    t.links.new(node.outputs[0],t.nodes.get('Material Output').inputs[0])
    return m
ink=textmat('Type',(1.8,2,2.3));dim=textmat('Secondary',(.56,.79,1.07));accent=textmat('Mint',(.05,1.6,1.25))
regular=bpy.data.fonts.load('/System/Library/Fonts/Supplemental/Arial.ttf')
bold=bpy.data.fonts.load('/System/Library/Fonts/Supplemental/Arial Bold.ttf')
def label(body,x,y,size,mat=ink,strong=False):
    d=bpy.data.curves.new(body,'FONT');d.body=body;d.size=size;d.font=bold if strong else regular
    o=bpy.data.objects.new(body,d);sc.collection.objects.link(o);d.materials.append(mat)
    o.location=cam.location+rot@Vector((x-.60,y,-4));o.rotation_euler=cam.rotation_euler;o.visible_shadow=False
label('R I N G L A B    /    0'+str(case+1),-5.85,3.12,.215,accent,True)
label(['Empty array','Side view','Oblique drive','High source'][case],-5.85,2.35,.56,ink,True)
label('TX '+str(tx)+'  /  '+pol+'     2.437 GHz',-5.85,1.91,.26,dim)
label('FIELD CUTAWAY',-5.85,.95,.20,accent,True)
for j,(txt,col) in enumerate([('Positive front',(2.4,.25,.04)),('Negative front',(.075,.62,2.4)),('Transmitter',(2.5,1.4,.015)),('255 receivers',(.56,1.7,2.2))]):
    y=.52-.368*j
    label('●',-5.85,y,.26,textmat(txt,col));label(txt,-5.54,y,.238)
label('32 sites  ×  8 rows',-5.85,-1.79,.237,ink,True)
label('10 mm sampling grid',-5.85,-2.16,.216,dim)
label('Reconstructed air field',-5.85,-2.53,.216,dim)
label('Phantom geometry supplied' if case else 'Empty reference run',-5.85,-2.9,.216,dim)
sc.render.filepath='/tmp/cutaway.png' if preview else str(dest/f'cutaway_{case}_{tx}{pol}.png')
if case==2 and not preview:
    # Use installed fonts without bundling external font files.
    bpy.ops.wm.save_as_mainfile(filepath=str(dest/'oblique.blend'),compress=True)
bpy.ops.render.render(write_still=True)
