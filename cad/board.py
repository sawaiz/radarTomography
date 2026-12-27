"""Generate KiCad 10 antenna validation and active placement boards."""
import pcbnew as k
import json
from pathlib import Path
base=Path(__file__).parent
cfg=json.loads((base/'parameters.json').read_text())
diameter,feed,rev=cfg.get('side_mm',cfg['disk_mm']),cfg['feed_mm'],cfg['revision']
pitch=cfg['pitch_mm']
inner,outer=pitch/2,1.5*pitch
assert 50<=pitch and outer+diameter/2<=120 and 3.5<=feed<=8.5 and 27<=diameter<=34.5
lib=Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints')
mm=k.FromMM
def pt(x,y):return k.VECTOR2I(mm(100+x),mm(150+y))
def size(x,y):return k.VECTOR2I(mm(x),mm(y))

def build(active):
    b=k.BOARD()
    b.SetCopperLayerCount(4)
    b.GetDesignSettings().m_MinHoleClearance=mm(.2)
    name='C3-active' if active else 'Antenna8'
    def net(s):
        n=k.NETINFO_ITEM(b,s)
        b.Add(n)
        return n
    gnd=net('GND')
    def edge(x,y,x1,y1):
        a=k.PCB_SHAPE(b)
        a.SetShape(k.SHAPE_T_SEGMENT)
        a.SetLayer(k.Edge_Cuts)
        a.SetStart(pt(x,y));a.SetEnd(pt(x1,y1));a.SetWidth(mm(.05));b.Add(a)
    for i in [-1,1]:
        edge(-25,125*i,25,125*i)
        if i==-1 or not active:edge(25*i,-125,25*i,125)
    if active:
        path=[(25,-125),(25,-7),(13,-7),(13,7),(25,7),(25,125)]
        for a,c in zip(path,path[1:]):edge(*a,*c)
    def label(t,x,y,back=False):
        a=k.PCB_TEXT(b);a.SetText(t);a.SetPosition(pt(x,y));a.SetTextSize(size(1,1))
        a.SetTextThickness(mm(.16));a.SetLayer(k.B_SilkS if back else k.F_SilkS)
        a.SetMirrored(back);b.Add(a)
    def fp(ref,x,y):
        f=k.FOOTPRINT(b);f.SetReference(ref);f.SetPosition(pt(x,y))
        f.Reference().SetVisible(False);f.Value().SetVisible(False)
        b.Add(f);return f
    def pad(f,num,n,x,y,d,drill=0,layer=None):
        p=k.PAD(f);p.SetShape(k.PAD_SHAPE_RECT if layer==k.F_Cu and cfg.get("shape")=="square" else k.PAD_SHAPE_CIRCLE)
        p.SetPosition(pt(x,y));p.SetSize(size(d,d))
        if drill:
            p.SetAttribute(k.PAD_ATTRIB_PTH if n else k.PAD_ATTRIB_NPTH)
            p.SetDrillSize(size(drill,drill))
            ls=p.PTHMask() if n else p.UnplatedHoleMask()
            if n:ls.RemoveLayer(k.F_Mask)
        else:
            p.SetAttribute(k.PAD_ATTRIB_SMD);ls=k.LSET();ls.AddLayer(layer)
            if layer==k.B_Cu:ls.AddLayer(k.B_Mask)
        p.SetLayerSet(ls);p.SetNumber(num)
        if n:p.SetNet(n)
        f.Add(p)
    for i,(x,y) in enumerate([(x,y) for x in (-20,20) for y in (-119,119)]):
        pad(fp('H%d'%(i+1),x,y),'',None,x,y,3.2,3.2)
    for j in range(4):
        y=(1.5-j)*pitch
        f=fp('AE%d'%(j+1),0,y)
        n=net('DISK%d'%(j+1))
        pad(f,'1',n,0,y,diameter,layer=k.F_Cu)
        for t,(x,v) in enumerate([(feed,y),(0,y+feed)]):
            pad(f,'1',n,x,v,1.3,cfg["probe_drill_mm"])
            label(str(2*j+t+1),x-2.5,v,True)
            if not active:
                xx=x+2.7*(1-t);yy=v+2.7*t
                pad(f,'2',gnd,xx,yy,2.4,layer=k.B_Cu)
                via=k.PCB_VIA(b);via.SetPosition(pt(xx,yy));via.SetWidth(mm(.7));via.SetDrill(mm(.3));via.SetNet(gnd);b.Add(via)
    for layer in (k.In2_Cu,):
        z=k.ZONE(b);z.SetLayer(layer);z.SetNet(gnd);z.SetLocalClearance(mm(.35))
        z.SetPadConnection(k.ZONE_CONNECTION_FULL)
        z.Outline().NewOutline()
        for x,y in [(-25,-125),(25,-125),(25,125),(-25,125)]:z.Outline().Append(pt(x,y))
        b.Add(z)
    label('RINGLAB     /     '+name+'     /     '+rev,0,-pitch)
    label(f'{diameter:g} mm     +     {pitch:g} mm     /     TRIAL',0,pitch)
    if active:
        nets={'GND':gnd}
        for item in b.GetNetsByNetcode().values():
            nets[item.GetNetname()]=item
        def use(s):
            if s not in nets:nets[s]=net(s)
            return nets[s]
        parts={}
        def place(ref,value,foot,x,y,pins,rot=0):
            folder,file=foot.split(':')
            f=k.FootprintLoad(str(lib/(folder+'.pretty')),file)
            if not f:raise ValueError(foot)
            f.SetReference(ref);f.SetValue(value);f.SetPosition(pt(x,y))
            b.Add(f);f.Flip(pt(x,y),k.FLIP_DIRECTION_LEFT_RIGHT)
            f.SetOrientationDegrees(rot)
            f.Reference().SetVisible(False)
            for p in f.Pads():
                s=pins.get(p.GetNumber())
                if s:p.SetNet(use(s))
            parts[ref]=f
        def con(s):return {str(i+1):v for i,v in enumerate(s.split()) if v!='-'}
        place('U1','ESP32-C3FH4','Package_DFN_QFN:QFN-32-1EP_5x5mm_P0.5mm_EP3.3x3.3mm',-8,0,
              con('RF 3V3 3V3 - - IO2 EN SEL1 SEL2 SEL3 3V3 STATUS ACT IO8 BOOT - 3V3 VDD_SPI - - - - - - DM DP RX TX XN XP 3V3 3V3 GND'),180)
        usb={key:'GND' for key in ['A1','B12','A12','B1','SH']}
        usb.update({key:'VBUS' for key in ['A4','B9','A9','B4']})
        usb.update(A5='CC1',B5='CC2',A6='D+',B6='D+',A7='D-',B7='D-')
        place('J1','USB-C','Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal',9.325,0,usb,-90)
        place('Y1','40MHz','Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm',-11,-7,con('XP GND XN GND'))
        place('U3','AP2112K-3.3','Package_TO_SOT_SMD:SOT-23-5',12,12,con('VBUS GND VBUS - 3V3'))
        for i,y in enumerate([-13,13]):
            place('SW%d'%(i+1),['BOOT','RESET'][i],'Button_Switch_SMD:Panasonic_EVQPUJ_EVQPUA',-17,y,con(['BOOT GND','EN GND'][i]))
        def passive(ref,val,x,y,pins,ang=0,rf=False):
            part={'C':'Capacitor','R':'Resistor','L':'Inductor'}[ref[0]]
            dim='0402_1005Metric' if rf else '0603_1608Metric'
            place(ref,val,part+'_SMD:'+ref[0]+'_'+dim,x,y,con(pins),ang)
        for i,(signal,y) in enumerate(zip(['3V3','STATUS','ACT'],[-25,-19,17])):
            node='LED%d'%i
            place('D%d'%(i+1),['POWER','STATUS','RF'][i],'LED_SMD:LED_0603_1608Metric',20,y,con('GND '+node))
            passive('R%d'%(i+1),'1k',16,y,signal+' '+node)
        for i in range(3):
            passive('R%d'%(4+i),'10k',10+3*i,-10,'SEL%d V%d'%(i+1,i+1),90)
            passive('R%d'%(7+i),'15k',10+3*i,-14,'V%d GND'%(i+1),90)
        for i,(x,y,val,pins) in enumerate([
            (5,-7,'5k1','CC1 GND'),(5,7,'5k1','CC2 GND'),(-8,-10,'22','DM D-'),
            (-5,-10,'22','DP D+'),(-13,6,'10k','EN 3V3'),(-16,6,'10k','BOOT 3V3'),
            (-19,6,'10k','IO8 3V3'),(-22,6,'10k','IO2 3V3')]):
            passive('R%d'%(10+i),val,x,y,pins,90)
        for i,(x,y,val,node) in enumerate([
            (-16,-6,'10p','XP'),(-7,-7,'10p','XN'),(-11,10,'1u','EN'),
            (-4,5,'100n','3V3'),(-10,6,'100n','3V3'),(-13,0,'100n','3V3'),
            (8,13,'10u','VBUS'),(12,17,'10u','3V3'),(-8,9,'1u','VDD_SPI'),
            (-16,0,'10u','3V3'),(-19,0,'100n','3V3'),(2.8,-5.2,'100n','3V3')]):
            passive('C%d'%(i+1),val,x,y,node+' GND',90)
        passive('C13','DNP',-4.25,-3.3,'RF GND',90,True)
        passive('L1','TUNE',-3.5,-1.75,'RF ANT',0,True)
        passive('C14','DNP',-2.6,-3.3,'ANT GND',90,True)
        # Skyworks figure 5 top view, mirrored onto rear and rotated 90 degrees
        f=fp('U2',0,0);f.SetValue('SKY13418-485LF');f.SetLayer(k.B_Cu);f.SetAttributes(k.FP_SMD)
        parts['U2']=f
        model=k.FP_3DMODEL()
        model.m_Filename='${KIPRJMOD}/models/SKY13418-485LF-provisional.wrl'
        f.Add3DModel(model)
        pins=con('DISK4 DISK3 DISK3 3V3 V3 V2 V1 - DISK2 DISK2 DISK1 DISK1 ANT DISK4 GND')
        xy=[(-.9525,v) for v in [-.675,-.225,.225,.675]]+[(v,.9525) for v in [-.4,0,.4]]+[(.9525,v) for v in [.675,.225,-.225,-.675]]+[(v,-.9525) for v in [.4,0,-.4]]+[(0,0)]
        for i,(x,y) in enumerate(xy,1):
            p=k.PAD(f);p.SetShape(k.PAD_SHAPE_RECT);p.SetAttribute(k.PAD_ATTRIB_SMD)
            p.SetNumber(str(i));p.SetPosition(pt(y,x))
            p.SetSize(size(1,1) if i==15 else size(.2,.395) if abs(x)>.9 else size(.395,.2))
            ls=k.LSET()
            for l in [k.B_Cu,k.B_Paste,k.B_Mask]:ls.AddLayer(l)
            p.SetLayerSet(ls)
            if str(i) in pins:p.SetNet(use(pins[str(i)]))
            f.Add(p)
        def trace(n,path,width):
            for start,end in zip(path,path[1:]):
                t=k.PCB_TRACK(b);t.SetLayer(k.B_Cu);t.SetNet(use(n));t.SetWidth(mm(width))
                t.SetStart(pt(*start));t.SetEnd(pt(*end));b.Add(t)
        paths={
            14:[(-.9525,-.4),(-1.6,-.4),(-1.6,-6),(-2,-6.4),(-2,-(outer-2)+feed),(0,-outer+feed)],
            1:[(-.675,-.9525),(-.675,-2),(-1.1,-2.325),(-1.1,-outer+3.1),(2.1,-outer),(feed,-outer)],
            2:[(-.225,-.9525),(-.225,-2), (0,-2.225),(0,-inner+feed)],
            3:[(.225,-.9525),(.225,-1.6),(1,-2.375),(1,-(inner+1)+feed),(feed,-inner)],
            12:[(-.9525,.4),(-1.7,.4),(-2,.7),(-2,(outer-2)+feed),(0,outer+feed)],
            11:[(-.675,.9525),(-.675,1.9),(-1.1,2.225),(-1.1,outer-1.1-feed),(feed,outer)],
            10:[(-.225,.9525),(-.225,2),(0,2.225),(0,inner+feed)],
            9:[(.225,.9525),(.225,1.6),(1,2.375),(1,(inner+1)-feed),(feed,inner)]}
        for i,path in paths.items():
            trace(pins[str(i)],path[:3],.16)
            trace(pins[str(i)],path[2:],.34)
        trace("RF",[(-5.5625,-1.75),(-3.985,-1.75)],.2)
        trace("RF",[(-4.25,-2.82),(-4.25,-1.75)],.22)
        trace("ANT",[(-3.015,-1.75),(-2.6,-1.75),(-2.6,-.65),(-1.95,0),(-.9525,0)],.2)
        trace("ANT",[(-2.6,-2.82),(-2.6,-1.75)],.2)
        for x,y in [(-8,0),(-8,1),(-8,-1),(-.08,0)]:
            v=k.PCB_VIA(b);v.SetPosition(pt(x,y));v.SetNet(gnd)
            v.SetWidth(mm(cfg["via_pad_mm"]));v.SetDrill(mm(cfg["via_drill_mm"]));b.Add(v)
        label(rev+'   /   ENGINEERING SAMPLE',-10,-55,True)
        for i,(signal,x,y) in enumerate([('RX',-16,-20),('TX',-12,-20),('VBUS',9,22),('3V3',13,22),('GND',17,22)]):
            ref='TP'+str(i+1)
            f=fp(ref,x,y);f.SetLayer(k.B_Cu);f.SetValue(signal);parts[ref]=f
            pad(f,'1',use(signal),x,y,1.35,layer=k.B_Cu)
            label(signal,x,y+1.9,True)
        for i,(x,y) in enumerate([(-21,-108),(21,-108),(-21,108)]):
            f=fp('FID'+str(i+1),x,y)
            pad(f,'1',None,x,y,1,layer=k.B_Cu)
            list(f.Pads())[0].SetLocalSolderMaskMargin(mm(.5))
        label('BOOT',-17,-9,True);label('RST',-17,17,True)
        label('U1',-8,14,True);label('U2',0,14,True);label('*',-1.42,-1.47,True)
        import subprocess
        keys=list(nets)
        with (base/'geometry.dat').open('w') as fout:
            def obs(n,x,y,w,h,l,s):
                print(keys.index(n)+1 if n else -1,n or 'NC',x,y,w,h,l,s,file=fout)
            for ref,f in parts.items():
                for p in f.Pads():
                    if not p.IsOnLayer(k.B_Cu):continue
                    bb=p.GetBoundingBox()
                    x,y=p.GetPosition().x/1e6-100,p.GetPosition().y/1e6-150
                    n=p.GetNetname()
                    link=n and n not in ['RF','ANT'] and not n.startswith('DISK') and not (ref in ['U1','U2'] and n=='GND')
                    obs(n,x,y,bb.GetWidth()/1e6,bb.GetHeight()/1e6,-1 if p.GetDrillSize().x else 0,1 if link else 2)
            for t in b.GetTracks():
                x,y=t.GetStart().x/1e6-100,t.GetStart().y/1e6-150
                dx,dy=(t.GetEnd().x-t.GetStart().x)/1e6,(t.GetEnd().y-t.GetStart().y)/1e6
                count=int(max(abs(dx),abs(dy))*15)+1
                for i in range(count+1):
                    w=cfg["via_pad_mm"] if isinstance(t,k.PCB_VIA) else t.GetWidth()/1e6
                    obs(t.GetNetname(),x+dx*i/count,y+dy*i/count,w,w,-1 if isinstance(t,k.PCB_VIA) else 0,2)
            for y in (-inner,inner):
                for x,v in [(feed,y),(0,y+feed)]:obs('',x,v,1.3,1.3,-1,2)
        with (base/'geometry.dat').open() as src:
            routes=subprocess.check_output([str(base.resolve()/'routes'),str(diameter*2**.5 if cfg.get("shape")=="square" else diameter),str(pitch)],stdin=src,text=True)
        from collections import defaultdict
        used=defaultdict(set)
        for row in routes.splitlines():
            num,layer,x,y,u,v=map(float,row.split())
            if layer>=0:
                used[num,x,y].add(layer);used[num,u,v].add(layer)
        for row in routes.splitlines():
            num,layer,x,y,u,v=map(float,row.split())
            n=use(keys[int(num)-1])
            if layer<0:
                if keys[int(num)-1]!='GND' and len(used[num,x,y])<2:continue
                t=k.PCB_VIA(b);t.SetPosition(pt(x,y));t.SetWidth(mm(cfg["via_pad_mm"]));t.SetDrill(mm(cfg["via_drill_mm"]))
            else:
                t=k.PCB_TRACK(b);t.SetLayer([k.B_Cu,k.In1_Cu,k.F_Cu][int(layer)])
                t.SetStart(pt(x,y));t.SetEnd(pt(u,v));t.SetWidth(mm(.15))
            t.SetNet(n);b.Add(t)
        import csv
        with (base/'connections.csv').open('w',newline='') as h:
            w=csv.writer(h);w.writerow(['ref','value','pin','net','x_mm','y_mm'])
            for ref,f in parts.items():
                for p in f.Pads():
                    w.writerow([ref,f.GetValue(),p.GetNumber(),p.GetNetname(),round(p.GetPosition().x/1e6-100,4),round(p.GetPosition().y/1e6-150,4)])
    k.ZONE_FILLER(b).Fill(b.Zones())
    k.SaveBoard(str(base/(name+'.kicad_pcb')),b)
import sys
build("active" in sys.argv)
if "active" in sys.argv:
    import json
    pro=base/'C3-active.kicad_pro'
    data=json.loads(pro.read_text())
    data['board']['design_settings']['rules'].update(min_hole_clearance=.2,min_track_width=.15,min_through_hole_diameter=.3,min_via_annular_width=.1,min_via_diameter=.5)
    data['net_settings']['classes'][0].update(clearance=.15,via_diameter=.5,via_drill=.3)
    pro.write_text(json.dumps(data,indent=2))
    # JLC04161H-7628 example nominal 1.6 mm. Thickness values are in mm.
    layers = [
        ('F.SilkS','Top Silk Screen',None),('F.Mask','Top Solder Mask',.01),
        ('F.Cu','copper',.035),('dielectric 1','prepreg',.2104),
        ('In1.Cu','copper',.0152),('dielectric 2','core',1.065),
        ('In2.Cu','copper',.0152),('dielectric 3','prepreg',.2104),
        ('B.Cu','copper',.035),('B.Mask','Bottom Solder Mask',.01),
        ('B.SilkS','Bottom Silk Screen',None)]
    stack='(stackup\n'
    for name,kind,thick in layers:
        stack+=f'(layer "{name}" (type "{kind}")'
        if thick:stack+=f' (thickness {thick})'
        if 'dielectric' in name:stack+=' (material "FR4") (epsilon_r 4.3) (loss_tangent 0.018)'
        stack+=')\n'
    stack+=')'
    board=base/'C3-active.kicad_pcb'
    board.write_text(board.read_text().replace('(setup\n','(setup\n'+stack+'\n',1))

    # Derive the exposed variant from exactly the same routing and pad IDs.
    import re
    copper=board.read_text()
    exposed,count=re.subn(r'\(layers "F.Cu"\)', '(layers "F.Cu" "F.Mask")', copper)
    assert count==4,count
    (base/'C3-exposed.kicad_pcb').write_text(exposed)
    (base/'C3-exposed.kicad_pro').write_text(pro.read_text().replace('C3-active','C3-exposed'))
