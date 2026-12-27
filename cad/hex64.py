"""Generate RingLab HEX-64 active and passive KiCad boards.

A0 analytical starting point, not a validated design.  Run with KiCad's Python:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 cad/hex64.py
"""
import pcbnew as k
import json, math, subprocess, csv
from pathlib import Path
base = Path(__file__).parent
cfg = json.loads((base / 'hex_parameters.json').read_text())
lib = Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints')
mm = k.FromMM
rev = cfg['revision']
pcb_af = cfg['pcb_af_mm']
notch_start = cfg['usb_notch_start_mm']
notch_half = cfg['usb_notch_half_mm']
driven_af = cfg['driven_af_mm']
passive_af = cfg['passive_af_mm']
probe_r = cfg['feed_radius_mm']
angles = cfg['feed_angles_deg']


def pt(x, y):
    return k.VECTOR2I(mm(100 + x), mm(150 + y))


def size(x, y):
    return k.VECTOR2I(mm(x), mm(y))


def hexpts(af):
    """Regular hexagon across flats af, flat sides left/right, vertices top/bottom."""
    rc = af / math.sqrt(3)
    return [(af / 2, rc / 2), (0, rc), (-af / 2, rc / 2),
            (-af / 2, -rc / 2), (0, -rc), (af / 2, -rc / 2)]


def board_outline():
    p = hexpts(pcb_af)
    # p[5] is the lower end of the right flat side; cut the USB recess there.
    return [p[0], p[1], p[2], p[3], p[4], p[5],
            (pcb_af / 2, -notch_half), (notch_start, -notch_half),
            (notch_start, notch_half), (pcb_af / 2, notch_half)]


def build_active():
    b = k.BOARD()
    b.SetCopperLayerCount(4)
    b.GetDesignSettings().m_MinHoleClearance = mm(.2)
    nets = {}

    def net(s):
        if s not in nets:
            n = k.NETINFO_ITEM(b, s)
            b.Add(n)
            nets[s] = n
        return nets[s]

    gnd = net('GND')
    patch = net('PATCH')
    net('CAL'); net('REF')

    def edge(x, y, x1, y1):
        a = k.PCB_SHAPE(b)
        a.SetShape(k.SHAPE_T_SEGMENT)
        a.SetLayer(k.Edge_Cuts)
        a.SetStart(pt(x, y)); a.SetEnd(pt(x1, y1)); a.SetWidth(mm(.05))
        b.Add(a)

    out = board_outline()
    for a, c in zip(out, out[1:] + out[:1]):
        edge(*a, *c)

    def label(t, x, y, back=False):
        a = k.PCB_TEXT(b); a.SetText(t); a.SetPosition(pt(x, y))
        a.SetTextSize(size(1, 1)); a.SetTextThickness(mm(.16))
        a.SetLayer(k.B_SilkS if back else k.F_SilkS)
        a.SetMirrored(back); b.Add(a)

    def fp(ref, x, y):
        f = k.FOOTPRINT(b); f.SetReference(ref); f.SetPosition(pt(x, y))
        f.Reference().SetVisible(False); f.Value().SetVisible(False)
        b.Add(f); return f

    def pad(f, num, n, x, y, d, drill=0, layer=None):
        p = k.PAD(f)
        p.SetShape(k.PAD_SHAPE_CIRCLE)
        p.SetPosition(pt(x, y)); p.SetSize(size(d, d))
        if drill:
            p.SetAttribute(k.PAD_ATTRIB_PTH if n else k.PAD_ATTRIB_NPTH)
            p.SetDrillSize(size(drill, drill))
            ls = p.PTHMask() if n else p.UnplatedHoleMask()
            if n:
                ls.RemoveLayer(k.F_Mask)
        else:
            p.SetAttribute(k.PAD_ATTRIB_SMD)
            ls = k.LSET(); ls.AddLayer(layer)
            if layer == k.B_Cu:
                ls.AddLayer(k.B_Mask)
        p.SetLayerSet(ls); p.SetNumber(num)
        if n:
            p.SetNet(n)
        f.Add(p)

    parts = {}

    # Six radial probes on the hexagonal driven patch, 30+60k degrees.
    f = fp('PROBE', 0, 0); parts['PROBE'] = f
    for i, a in enumerate(angles):
        x = probe_r * math.cos(math.radians(a)); y = probe_r * math.sin(math.radians(a))
        pad(f, '1', patch, x, y, 1.3, cfg['probe_drill_mm'])
        label(str(i + 1), x + 0.9, y + 0.9, True)

    # Three housing-registration holes and three fiducials.
    for i, a in enumerate(cfg['alignment_hole_deg']):
        x = cfg['alignment_hole_radius_mm'] * math.cos(math.radians(a))
        y = cfg['alignment_hole_radius_mm'] * math.sin(math.radians(a))
        f = fp('AH%d' % (i + 1), x, y); parts[f.GetReference()] = f
        pad(f, '', None, x, y, cfg['alignment_hole_drill_mm'], cfg['alignment_hole_drill_mm'])
    for i, a in enumerate(cfg['fiducial_deg']):
        x = cfg['fiducial_radius_mm'] * math.cos(math.radians(a))
        y = cfg['fiducial_radius_mm'] * math.sin(math.radians(a))
        f = fp('FID%d' % (i + 1), x, y); parts[f.GetReference()] = f
        pad(f, '1', None, x, y, 1.0, layer=k.B_Cu)
        list(f.Pads())[0].SetLocalSolderMaskMargin(mm(.5))

    def place(ref, value, foot, x, y, pins, rot=0):
        folder, file = foot.split(':')
        f = k.FootprintLoad(str(lib / (folder + '.pretty')), file)
        if not f:
            raise ValueError(foot)
        f.SetReference(ref); f.SetValue(value); f.SetPosition(pt(x, y))
        b.Add(f); f.Flip(pt(x, y), k.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetOrientationDegrees(rot)
        f.Reference().SetVisible(False)
        for p in f.Pads():
            s = pins.get(p.GetNumber())
            if s:
                p.SetNet(net(s))
        parts[ref] = f

    def con(s):
        return {str(i + 1): v for i, v in enumerate(s.split()) if v != '-'}

    def passive(ref, val, x, y, pins, ang=0, rf=False):
        part = {'C': 'Capacitor', 'R': 'Resistor', 'L': 'Inductor'}[ref[0]]
        dim = '0402_1005Metric' if rf else '0603_1608Metric'
        place(ref, val, part + '_SMD:' + ref[0] + '_' + dim, x, y, con(pins), ang)

    # ---- unchanged radio section from the P3 board -------------------------
    place('U1', 'ESP32-C3FH4', 'Package_DFN_QFN:QFN-32-1EP_5x5mm_P0.5mm_EP3.3x3.3mm', -8, 0,
          con('RF 3V3 3V3 - - IO2 EN SEL1 SEL2 SEL3 3V3 STATUS ACT IO8 BOOT - 3V3 VDD_SPI - - - - - - DM DP RX TX XN XP 3V3 3V3 GND'), 180)
    usb = {key: 'GND' for key in ['A1', 'B12', 'A12', 'B1', 'SH']}
    usb.update({key: 'VBUS' for key in ['A4', 'B9', 'A9', 'B4']})
    usb.update(A5='CC1', B5='CC2', A6='D+', B6='D+', A7='D-', B7='D-')
    place('J1', 'USB-C', 'Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal', cfg['usb_x_mm'], 0, usb, -90)
    place('Y1', '40MHz', 'Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm', -11, -7, con('XP GND XN GND'))
    place('U3', 'AP2112K-3.3', 'Package_TO_SOT_SMD:SOT-23-5', 12, 12, con('VBUS GND VBUS - 3V3'))
    for i, y in enumerate([-13, 13]):
        place('SW%d' % (i + 1), ['BOOT', 'RESET'][i], 'Button_Switch_SMD:Panasonic_EVQPUJ_EVQPUA', -17, y, con(['BOOT GND', 'EN GND'][i]))
    for i, (signal, y) in enumerate(zip(['3V3', 'STATUS', 'ACT'], [-16, -11, 17])):
        node = 'LED%d' % i
        place('D%d' % (i + 1), ['POWER', 'STATUS', 'RF'][i], 'LED_SMD:LED_0603_1608Metric', 20, y, con('GND ' + node))
        passive('R%d' % (i + 1), '1k', 16, y, signal + ' ' + node)
    for i in range(3):
        passive('R%d' % (4 + i), '10k', 10 + 3 * i, -10, 'SEL%d V%d' % (i + 1, i + 1), 90)
        passive('R%d' % (7 + i), '15k', 10 + 3 * i, -14, 'V%d GND' % (i + 1), 90)
    for i, (x, y, val, pins) in enumerate([
            (5, -7, '5k1', 'CC1 GND'), (5, 7, '5k1', 'CC2 GND'), (-8, -10, '22', 'DM D-'),
            (-5, -10, '22', 'DP D+'), (-13, 6, '10k', 'EN 3V3'), (-16, 6, '10k', 'BOOT 3V3'),
            (-19, 6, '10k', 'IO8 3V3'), (-22, 6, '10k', 'IO2 3V3')]):
        passive('R%d' % (10 + i), val, x, y, pins, 90)
    for i, (x, y, val, node) in enumerate([
            (-16, -6, '10p', 'XP'), (-7, -7, '10p', 'XN'), (-11, 10, '1u', 'EN'),
            (-4, 5, '100n', '3V3'), (-10, 6, '100n', '3V3'), (-13, 0, '100n', '3V3'),
            (8, 13, '10u', 'VBUS'), (12, 17, '10u', '3V3'), (-8, 9, '1u', 'VDD_SPI'),
            (-16, 0, '10u', '3V3'), (-19, 0, '100n', '3V3'), (2.8, -5.2, '100n', '3V3')]):
        passive('C%d' % (i + 1), val, x, y, node + ' GND', 90)
    passive('C13', 'DNP', -4.25, -3.3, 'RF GND', 90, True)
    passive('L1', 'TUNE', -3.5, -1.75, 'RF ANT', 0, True)
    passive('C14', 'DNP', -2.6, -3.3, 'ANT GND', 90, True)
    # 50-ohm reference throw: placed so its REF pad is reachable from U2.

    # SKY13418-485LF, mirrored onto the rear and rotated 90 degrees (as P3).
    f = fp('U2', 0, 0); f.SetValue('SKY13418-485LF'); f.SetLayer(k.B_Cu); f.SetAttributes(k.FP_SMD)
    parts['U2'] = f
    model = k.FP_3DMODEL(); model.m_Filename = '${KIPRJMOD}/models/SKY13418-485LF-provisional.wrl'
    f.Add3DModel(model)
    pins = con('PATCH PATCH PATCH 3V3 V3 V2 V1 - PATCH PATCH PATCH - ANT - GND')
    xy = [(-.9525, v) for v in [-.675, -.225, .225, .675]] + [(v, .9525) for v in [-.4, 0, .4]] + \
         [(.9525, v) for v in [.675, .225, -.225, -.675]] + [(v, -.9525) for v in [.4, 0, -.4]] + [(0, 0)]
    for i, (x, y) in enumerate(xy, 1):
        p = k.PAD(f); p.SetShape(k.PAD_SHAPE_RECT); p.SetAttribute(k.PAD_ATTRIB_SMD)
        p.SetNumber(str(i)); p.SetPosition(pt(y, x))
        p.SetSize(size(1, 1) if i == 15 else size(.2, .395) if abs(x) > .9 else size(.395, .2))
        ls = k.LSET()
        for l in [k.B_Cu, k.B_Paste, k.B_Mask]:
            ls.AddLayer(l)
        p.SetLayerSet(ls)
        if str(i) in pins:
            p.SetNet(net(pins[str(i)]))
        f.Add(p)

    def trace(n, path, width):
        for start, end in zip(path, path[1:]):
            t = k.PCB_TRACK(b); t.SetLayer(k.B_Cu); t.SetNet(net(n)); t.SetWidth(mm(width))
            t.SetStart(pt(*start)); t.SetEnd(pt(*end)); b.Add(t)

    # ESP32 RF pin -> matching network -> switch common (ANT).
    trace('RF', [(-5.5625, -1.75), (-3.985, -1.75)], .2)
    trace('RF', [(-4.25, -2.82), (-4.25, -1.75)], .22)
    trace('ANT', [(-3.015, -1.75), (-2.6, -1.75), (-2.6, -.65), (-1.95, 0), (-.9525, 0)], .2)
    trace('ANT', [(-2.6, -2.82), (-2.6, -1.75)], .2)
    for x, y in [(-8, 0), (-8, 1), (-8, -1), (-.08, 0)]:
        v = k.PCB_VIA(b); v.SetPosition(pt(x, y)); v.SetNet(gnd)
        v.SetWidth(mm(cfg['via_pad_mm'])); v.SetDrill(mm(cfg['via_drill_mm'])); b.Add(v)

    # Six polarisation throws: pins 1,2,3,9,10,11 -> probes at 210,270,330,30,90,150 deg.
    # Pin 1 (lower-left) detours around the matching network.
    fan = {
        'PATCH': [  # all six traces are the patch net
            ([(-.675, -.9525), (-1.2, -2.2), (-2.2, -4.6), (-4.5, -5.6), (-6.928, -4.0)], .34),
            ([(-.225, -.9525), (0, -8.0)], .34),
            ([(.225, -.9525), (6.928, -4.0)], .34),
            ([(.225, .9525), (6.928, 4.0)], .34),
            ([(-.225, .9525), (0, 8.0)], .34),
            ([(-.675, .9525), (-6.928, 4.0)], .34),
        ]}
    for n, paths in fan.items():
        for pth, w in paths:
            trace(n, pth, w)

    # Throws 7 and 8 (calibration and 50-ohm reference) are left unconnected in A0.

    # Test points TP1..TP5 (same signals as P3).
    for i, (signal, x, y) in enumerate([('RX', -16, -20), ('TX', -12, -20), ('VBUS', 9, 22), ('3V3', 13, 22), ('GND', 17, 22)]):
        ref = 'TP' + str(i + 1)
        f = fp(ref, x, y); f.SetLayer(k.B_Cu); f.SetValue(signal); parts[ref] = f
        pad(f, '1', net(signal), x, y, 1.35, layer=k.B_Cu)
        label(signal, x, y + 1.9, True)

    label('BOOT', -17, -9, True); label('RST', -17, 17, True)
    label('U1', -8, 14, True); label('U2', 0, 14, True)
    label(rev + '   /   ' + 'HEX-64 ACTIVE', 0, -29, True)

    # Driven hexagonal patch on F.Cu (copper zone, full connection to probes).
    z = k.ZONE(b); z.SetLayer(k.F_Cu); z.SetNet(patch); z.SetLocalClearance(mm(.2))
    z.SetPadConnection(k.ZONE_CONNECTION_FULL)
    z.Outline().NewOutline()
    for x, y in hexpts(driven_af):
        z.Outline().Append(pt(x, y))
    b.Add(z)
    # L3 return plane (In2) over the whole hex board.
    for layer in (k.In2_Cu,):
        z = k.ZONE(b); z.SetLayer(layer); z.SetNet(gnd); z.SetLocalClearance(mm(.35))
        z.SetPadConnection(k.ZONE_CONNECTION_FULL)
        z.Outline().NewOutline()
        for x, y in out:
            z.Outline().Append(pt(x, y))
        b.Add(z)

    # ---- obstacle file + low-speed autorouter -----------------------------
    keys = list(nets)
    excl = net_names = ['RF', 'ANT', 'PATCH', 'CAL', 'REF']
    with (base / 'hex_geometry.dat').open('w') as fout:
        def obs(n, x, y, w, h, l, s):
            print(keys.index(n) + 1 if n else -1, n or 'NC', x, y, w, h, l, s, file=fout)
        for ref, f in parts.items():
            for p in f.Pads():
                if not p.IsOnLayer(k.B_Cu):
                    continue
                bb = p.GetBoundingBox()
                x, y = p.GetPosition().x / 1e6 - 100, p.GetPosition().y / 1e6 - 150
                n = p.GetNetname()
                link = n and n not in net_names and not n.startswith('DISK') and not (ref in ['U1', 'U2'] and n == 'GND')
                obs(n, x, y, bb.GetWidth() / 1e6, bb.GetHeight() / 1e6, -1 if p.GetDrillSize().x else 0, 1 if link else 2)
        for t in b.GetTracks():
            x, y = t.GetStart().x / 1e6 - 100, t.GetStart().y / 1e6 - 150
            dx, dy = (t.GetEnd().x - t.GetStart().x) / 1e6, (t.GetEnd().y - t.GetStart().y) / 1e6
            count = int(max(abs(dx), abs(dy)) * 15) + 1
            for i in range(count + 1):
                w = cfg['via_pad_mm'] if isinstance(t, k.PCB_VIA) else t.GetWidth() / 1e6
                obs(t.GetNetname(), x + dx * i / count, y + dy * i / count, w, w, -1 if isinstance(t, k.PCB_VIA) else 0, 2)
    with (base / 'hex_geometry.dat').open() as src:
        routes = subprocess.check_output(
            [str(base.resolve() / 'routes_hex'), '36.0', '0', str(pcb_af), str(notch_start), str(notch_half)],
            stdin=src, text=True)
    from collections import defaultdict
    used = defaultdict(set)
    for row in routes.splitlines():
        num, layer, x, y, u, v = map(float, row.split())
        if layer >= 0:
            used[num, x, y].add(layer); used[num, u, v].add(layer)
    for row in routes.splitlines():
        num, layer, x, y, u, v = map(float, row.split())
        n = net(keys[int(num) - 1])
        if layer < 0:
            if keys[int(num) - 1] != 'GND' and len(used[num, x, y]) < 2:
                continue
            t = k.PCB_VIA(b); t.SetPosition(pt(x, y)); t.SetWidth(mm(cfg['via_pad_mm'])); t.SetDrill(mm(cfg['via_drill_mm']))
        else:
            t = k.PCB_TRACK(b); t.SetLayer([k.B_Cu, k.In1_Cu, k.F_Cu][int(layer)])
            t.SetStart(pt(x, y)); t.SetEnd(pt(u, v)); t.SetWidth(mm(.15))
        t.SetNet(n); b.Add(t)

    with (base / 'hex-connections.csv').open('w', newline='') as h:
        w = csv.writer(h); w.writerow(['ref', 'value', 'pin', 'net', 'x_mm', 'y_mm'])
        for ref, f in parts.items():
            for p in f.Pads():
                w.writerow([ref, f.GetValue(), p.GetNumber(), p.GetNetname(),
                            round(p.GetPosition().x / 1e6 - 100, 4), round(p.GetPosition().y / 1e6 - 150, 4)])

    k.ZONE_FILLER(b).Fill(b.Zones())
    k.SaveBoard(str(base / 'HEX-active.kicad_pcb'), b)


def build_passive():
    b = k.BOARD(); b.SetCopperLayerCount(2)
    b.GetDesignSettings().m_MinHoleClearance = mm(.2)
    def edge(x, y, x1, y1):
        a = k.PCB_SHAPE(b); a.SetShape(k.SHAPE_T_SEGMENT); a.SetLayer(k.Edge_Cuts)
        a.SetStart(pt(x, y)); a.SetEnd(pt(x1, y1)); a.SetWidth(mm(.05)); b.Add(a)
    out = hexpts(pcb_af)
    for a, c in zip(out, out[1:] + out[:1]):
        edge(*a, *c)
    n = k.NETINFO_ITEM(b, 'PASSIVE'); b.Add(n)
    # Small same-net pad so the floating patch zone is not an isolated copper fill.
    ff = k.FOOTPRINT(b); ff.SetReference('PPATCH'); ff.SetPosition(pt(0, 0))
    ff.Reference().SetVisible(False); ff.Value().SetVisible(False); b.Add(ff)
    pp = k.PAD(ff); pp.SetShape(k.PAD_SHAPE_CIRCLE); pp.SetPosition(pt(0, 0))
    pp.SetSize(size(.5, .5)); pp.SetAttribute(k.PAD_ATTRIB_SMD)
    ls = k.LSET(); ls.AddLayer(k.B_Cu); ls.AddLayer(k.B_Mask); pp.SetLayerSet(ls)
    pp.SetNumber('1'); pp.SetNet(n); ff.Add(pp)
    f = k.FOOTPRINT(b); f.SetReference('AH1'); f.SetPosition(pt(0, 0))
    f.Reference().SetVisible(False); f.Value().SetVisible(False); b.Add(f)
    for i, a in enumerate(cfg['alignment_hole_deg']):
        x = cfg['alignment_hole_radius_mm'] * math.cos(math.radians(a))
        y = cfg['alignment_hole_radius_mm'] * math.sin(math.radians(a))
        ff = k.FOOTPRINT(b); ff.SetReference('AHP%d' % (i + 1)); ff.SetPosition(pt(x, y))
        ff.Reference().SetVisible(False); ff.Value().SetVisible(False); b.Add(ff)
        p = k.PAD(ff); p.SetShape(k.PAD_SHAPE_CIRCLE); p.SetPosition(pt(x, y))
        p.SetSize(size(cfg['alignment_hole_drill_mm'], cfg['alignment_hole_drill_mm']))
        p.SetDrillSize(size(cfg['alignment_hole_drill_mm'], cfg['alignment_hole_drill_mm']))
        p.SetAttribute(k.PAD_ATTRIB_NPTH); p.SetLayerSet(p.UnplatedHoleMask()); p.SetNumber('')
        ff.Add(p)
    z = k.ZONE(b); z.SetLayer(k.B_Cu); z.SetNet(n); z.SetLocalClearance(mm(.2))
    z.SetPadConnection(k.ZONE_CONNECTION_FULL)
    z.Outline().NewOutline()
    for x, y in hexpts(passive_af):
        z.Outline().Append(pt(x, y))
    b.Add(z)
    t = k.PCB_TEXT(b); t.SetText(rev + '  /  PASSIVE HEX'); t.SetPosition(pt(0, -24))
    t.SetTextSize(size(1, 1)); t.SetTextThickness(mm(.16)); t.SetLayer(k.F_SilkS); b.Add(t)
    k.ZONE_FILLER(b).Fill(b.Zones())
    k.SaveBoard(str(base / 'HEX-passive.kicad_pcb'), b)


def build_tile():
    """Clean driven-patch RF coupon: hex patch, six probe holes, L3 ground."""
    b = k.BOARD(); b.SetCopperLayerCount(4)
    b.GetDesignSettings().m_MinHoleClearance = mm(.2)
    def edge(x, y, x1, y1):
        a = k.PCB_SHAPE(b); a.SetShape(k.SHAPE_T_SEGMENT); a.SetLayer(k.Edge_Cuts)
        a.SetStart(pt(x, y)); a.SetEnd(pt(x1, y1)); a.SetWidth(mm(.05)); b.Add(a)
    out = hexpts(pcb_af)
    for a, c in zip(out, out[1:] + out[:1]):
        edge(*a, *c)
    patch = k.NETINFO_ITEM(b, 'PATCH'); b.Add(patch)
    gnd = k.NETINFO_ITEM(b, 'GND'); b.Add(gnd)
    f = k.FOOTPRINT(b); f.SetReference('PROBE'); f.SetPosition(pt(0, 0))
    f.Reference().SetVisible(False); f.Value().SetVisible(False); b.Add(f)
    for a in angles:
        x = probe_r * math.cos(math.radians(a)); y = probe_r * math.sin(math.radians(a))
        p = k.PAD(f); p.SetShape(k.PAD_SHAPE_CIRCLE); p.SetPosition(pt(x, y))
        p.SetSize(size(1.3, 1.3)); p.SetDrillSize(size(cfg['probe_drill_mm'], cfg['probe_drill_mm']))
        p.SetAttribute(k.PAD_ATTRIB_PTH); ls = p.PTHMask(); ls.RemoveLayer(k.F_Mask); p.SetLayerSet(ls)
        p.SetNumber('1'); p.SetNet(patch); f.Add(p)
    z = k.ZONE(b); z.SetLayer(k.F_Cu); z.SetNet(patch); z.SetLocalClearance(mm(.2))
    z.SetPadConnection(k.ZONE_CONNECTION_FULL); z.Outline().NewOutline()
    for x, y in hexpts(driven_af):
        z.Outline().Append(pt(x, y))
    b.Add(z)
    z = k.ZONE(b); z.SetLayer(k.In2_Cu); z.SetNet(gnd); z.SetLocalClearance(mm(.35))
    z.SetPadConnection(k.ZONE_CONNECTION_FULL); z.Outline().NewOutline()
    for x, y in out:
        z.Outline().Append(pt(x, y))
    b.Add(z)
    gf = k.FOOTPRINT(b); gf.SetReference('GND1'); gf.SetPosition(pt(0, -20))
    gf.Reference().SetVisible(False); gf.Value().SetVisible(False); b.Add(gf)
    gp = k.PAD(gf); gp.SetShape(k.PAD_SHAPE_CIRCLE); gp.SetPosition(pt(0, -20))
    gp.SetSize(size(1.3, 1.3)); gp.SetDrillSize(size(cfg['probe_drill_mm'], cfg['probe_drill_mm']))
    gp.SetAttribute(k.PAD_ATTRIB_PTH); gls = gp.PTHMask(); gls.RemoveLayer(k.F_Mask); gp.SetLayerSet(gls)
    gp.SetNumber('1'); gp.SetNet(gnd); gf.Add(gp)
    t = k.PCB_TEXT(b); t.SetText(rev + ' TILE'); t.SetPosition(pt(0, 22))
    t.SetTextSize(size(.9, .9)); t.SetTextThickness(mm(.15)); t.SetLayer(k.F_SilkS); b.Add(t)
    k.ZONE_FILLER(b).Fill(b.Zones())
    k.SaveBoard(str(base / 'HEX-tile.kicad_pcb'), b)


def projects_and_stackup():
    pro = json.loads((base / 'C3-active.kicad_pro').read_text())
    pro['meta']['filename'] = 'HEX-active.kicad_pro'
    (base / 'HEX-active.kicad_pro').write_text(json.dumps(pro, indent=2))
    pro['meta']['filename'] = 'HEX-passive.kicad_pro'
    (base / 'HEX-passive.kicad_pro').write_text(json.dumps(pro, indent=2))
    pro['meta']['filename'] = 'HEX-tile.kicad_pro'
    (base / 'HEX-tile.kicad_pro').write_text(json.dumps(pro, indent=2))
    stack = '''(stackup
(layer "F.SilkS" (type "Top Silk Screen"))
(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
(layer "F.Cu" (type "copper") (thickness 0.035))
(layer "dielectric 1" (type "prepreg") (thickness 0.2104) (material "FR4") (epsilon_r 4.3) (loss_tangent 0.018))
(layer "In1.Cu" (type "copper") (thickness 0.0152))
(layer "dielectric 2" (type "core") (thickness 1.065) (material "FR4") (epsilon_r 4.3) (loss_tangent 0.018))
(layer "In2.Cu" (type "copper") (thickness 0.0152))
(layer "dielectric 3" (type "prepreg") (thickness 0.2104) (material "FR4") (epsilon_r 4.3) (loss_tangent 0.018))
(layer "B.Cu" (type "copper") (thickness 0.035))
(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
(layer "B.SilkS" (type "Bottom Silk Screen"))
)'''
    p = base / 'HEX-active.kicad_pcb'
    p.write_text(p.read_text().replace('(setup\n', '(setup\n' + stack + '\n', 1))
    stack2 = '''(stackup
(layer "F.SilkS" (type "Top Silk Screen"))
(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
(layer "F.Cu" (type "copper") (thickness 0.035))
(layer "dielectric 1" (type "core") (thickness 1.53) (material "FR4") (epsilon_r 4.3) (loss_tangent 0.018))
(layer "B.Cu" (type "copper") (thickness 0.035))
(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
(layer "B.SilkS" (type "Bottom Silk Screen"))
)'''
    p = base / 'HEX-passive.kicad_pcb'
    p.write_text(p.read_text().replace('(setup\n', '(setup\n' + stack2 + '\n', 1))
    p = base / 'HEX-tile.kicad_pcb'
    p.write_text(p.read_text().replace('(setup\n', '(setup\n' + stack + '\n', 1))


if __name__ == '__main__':
    build_active()
    build_passive()
    build_tile()
    projects_and_stackup()
    print('Wrote HEX-active, HEX-passive and HEX-tile')
