"""Piecewise thoracic model using CSXCAD axial polygons for older Windows builds."""
import numpy as np
from xml.etree.ElementTree import SubElement as E
def add_torso(props,data,band):
    layers=[]
    for name,(eps,sig) in zip(data['names'],data[band]):
        obj=E(props,'Material',Name=str(name).replace(' ','_'))
        E(obj,'Property',Epsilon=str(eps),Kappa=str(sig))
        layers.append(E(obj,'Primitives'))
    def oval(k,x,y,w,h,z0,z1,priority=1):
        a=np.arange(32)*np.pi/16
        t=E(layers[k],'LinPoly',Priority=str(priority),Elevation=str(z0),Length=str(z1-z0),NormDir='2')
        for u,v in zip(x+w*np.cos(a),y+h*np.sin(a)):E(t,'Vertex',X1=str(u),X2=str(v))
    for p,(k,w,h) in enumerate([(1,160,110),(2,156,106),(3,141,91),(2,128,78)],1):
        oval(k,0,0,w,h,-200,200,p)
    for lo,hi,s in [(-120,-84,.56),(-84,-40,.83),(-40,80,1),(80,128,.82),(128,172,.54)]:
        for d in [-1,1]:oval(4,d*71,0,51*s,65*s,lo,hi,5)
    oval(13,35,2,87,59,-200,-124,6)
    oval(16,0,0,124,73,-124,-116,7)
    for lo,hi,s in [(-72,-36,.72),(-36,32,1),(32,60,.7)]:
        oval(5,-16,14,42*s,36*s,lo,hi,8)
        oval(6,-14,14,24*s,18*s,lo,hi,9)
    for x in [-20,21]:
        oval(15,x,-25,12,12,-200,200,10)
        oval(6,x,-25,8,8,-200,200,11)
    oval(12,0,-17,6,6,-200,200,11)
    oval(14,0,5,12,12,56,200,12)
    oval(0,0,5,8,8,56,200,13)
    oval(7,0,-51,28,21,-200,200,13)
    oval(8,0,-51,22,15,-200,200,14)
    oval(11,0,-64,10,9,-200,200,15)
    oval(10,0,-64,6,5,-200,200,16)
    for z in range(-156,157,28):
        for d in [-1,1]:oval(7,134*d,0,5,20,z-4,z+4,17)
        oval(9,0,84,33,6,z-4,z+4,18)
    oval(7,0,84,15,7,-116,116,19)
