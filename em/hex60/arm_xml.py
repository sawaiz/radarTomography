"""Portable, CLI-only openEMS input for the same A16 geometry and feed numbering."""
import sys
import xml.etree.ElementTree as ET
import numpy as np
from a16_arm_fdtd import forearm,tile,X,Z

def elem(node,name,**attrs):
    return ET.SubElement(node,name,{k:str(v) for k,v in attrs.items()})

class Wrapper:
    def __init__(self,node):self.node=node
    def AddBox(self,start,stop,priority):
        b=elem(self.node,'Box',Priority=priority)
        for k,pos in zip(['P1','P2'],[start,stop]):
            elem(b,k,**dict(zip('XYZ',pos)))
    def AddMaterial(self,name,epsilon,kappa):
        m=elem(self.node,'Material',Name=name)
        elem(m,'Property',Epsilon=epsilon,Kappa=kappa)
        return Wrapper(elem(m,'Primitives'))
    def AddLinPoly(self,p,axis,z,h,priority):
        t=elem(self.node,'LinPoly',Priority=priority,Elevation=z,Length=h,NormDir=2)
        for x,y in zip(*p):elem(t,'Vertex',X1=x,X2=y)
    def AddLumpedPort(self,i,R,a,b,axis,tx,priority):
        d='xyz'.index(axis)
        sign=int(np.sign(b[d]-a[d]))
        vec=[0,0,0];vec[d]=-sign
        def add(kind,name,aa,bb,**attrs):
            m=elem(self.node,kind,Name=name+str(i),**attrs)
            Wrapper(elem(m,'Primitives')).AddBox(aa,bb,priority)
        add('LumpedElement','port_resist_',a,b,Direction=d,Caps=1,R=R)
        if tx:add('Excitation','port_excite_',a,b,Type=0,Excite=','.join(map(str,vec)))
        add('ProbeBox','port_ut',a,b,Type=0,Weight=-sign)
        mid=(np.array(a)+b)/2
        add('ProbeBox','port_it',mid,mid,Type=1,Weight=sign,NormDir=d)

def save(scene):
    root=ET.Element('openEMS')
    f=elem(root,'FDTD',NumberOfTimesteps=8000,endCriteria=.0001,f_max=3290000000)
    elem(f,'Excitation',Type=0,f0=2440000000,fc=850000000)
    elem(f,'BoundaryCond',**{a+b:'PML_8' for a in 'xyz' for b in ('min','max')})
    s=elem(root,'ContinuousStructure',CoordSystem=0)
    obj=Wrapper(elem(s,'Properties'))
    metal=Wrapper(elem(elem(obj.node,'Metal',Name='TilePEC'),'Primitives'))
    for i in range(128):tile(obj,metal,i,128)
    forearm(obj,scene)
    mesh=elem(s,'RectilinearGrid',DeltaUnit=.001,CoordSystem=0)
    for k,g in zip('XYZ',[X,X,Z]):elem(mesh,k+'Lines').text=','.join(map(str,g))
    ET.ElementTree(root).write('geometry.xml')
if __name__=='__main__':save(sys.argv[1])
