"""Generate the concept A16 60 mm hex KiCad 10 PCB with ESP32-C5HR8 + 16 MB QIO flash.

IMPORTANT: This is a concept layout / mechanical-and-memory-envelope PCB, NOT a
fabrication release. There is no schematic/ERC yet, the two BGS12WN6 SPDT
switches have no CAL throw, RF matching/feed transitions are unmodelled, and
ESP32-C5HR8 QFN48 flash pin assignments are provisional pending datasheet v1.5
PDF verification.

Embeds real KiCad 10 standard footprints from /Applications/KiCad/KiCad.app
for:
  * U1: ESP32-C5HR8-V1.2 (QFN-48-1EP 6x6mm, P0.4mm, EP4.2x4.2mm, thermal vias)
  * U2: GD25Q128ESIG 16 MB QIO flash (SOIC-8 5.3x5.3mm 208-mil wide body)
  * U3: MMC5983MA 3-axis magnetometer (LGA-16 3x3mm P0.5mm)
  * U4: H-bridge concept envelope (SOIC-8 3.9x4.9mm P1.27mm)
  * U5/U6: BGS12WN6 SPDT RF switches (custom 1.1x1.1mm TSNP-6 concept)
  * Y1: 48 MHz 3225 crystal placeholder + C40/C41 load caps (0402)
  * C1/C2/C3: VDD_SPI 1 uF, flash VCC 100 nF, U1 3V3 100 nF (0402)
  * J1: USB-C receptacle (tangent orientation at rear-bottom)

Run:
  .venv/bin/python cad/sawaiz_c5_60_hr8_pcb.py
"""
from __future__ import annotations

import math
import subprocess
import uuid
from pathlib import Path

KICAD_CLI = Path("/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli")
FP_ROOT = Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")
HERE = Path(__file__).resolve().parent
OUT_PCB = HERE / "SAWAIZ-C5-60-HR8.kicad_pcb"
OUT_DRC = HERE / "sawaiz-c5-60-hr8-drc.txt"
OUT_DRC_JSON = HERE / "sawaiz-c5-60-hr8-drc.json"
OUT_SVG = HERE / "SAWAIZ-C5-60-HR8.svg"
OUT_PNG_FRONT = Path(__file__).resolve().parents[1] / "renders" / "sawaiz_c5_60_hr8_pcb_front.png"
OUT_PNG_BACK = Path(__file__).resolve().parents[1] / "renders" / "sawaiz_c5_60_hr8_pcb_back.png"

# Board center on A4 sheet (mm)
CX, CY = 148.5, 105.0
PCB_AF = 60.0
PATCH_AF = 13.0
PATCH_KEEPOUT_AF = 17.0
IMAGE_PLANE_OUTER_AF = 44.0  # Keep B.Cu cleared under rim coils (>=45.46 mm AF)


def uid() -> str:
    return str(uuid.uuid4())


def parse_sexp(text: str):
    """Minimal KiCad S-expression parser."""
    tokens = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c.isspace():
            i += 1
        elif c in "()":
            tokens.append(c)
            i += 1
        elif c == '"':
            j = i + 1
            buf = []
            while j < n:
                ch = text[j]
                if ch == "\\" and j + 1 < n:
                    buf.append(text[j + 1])
                    j += 2
                elif ch == '"':
                    j += 1
                    break
                else:
                    buf.append(ch)
                    j += 1
            tokens.append(("str", "".join(buf)))
            i = j
        else:
            j = i
            while j < n and not text[j].isspace() and text[j] not in "()":
                j += 1
            tokens.append(text[i:j])
            i = j

    def read_list(idx):
        assert tokens[idx] == "("
        idx += 1
        lst = []
        while tokens[idx] != ")":
            if tokens[idx] == "(":
                sub, idx = read_list(idx)
                lst.append(sub)
            else:
                lst.append(tokens[idx])
                idx += 1
        return lst, idx + 1

    res, _ = read_list(0)
    return res


def fmt_sexp(node, indent: int = 0) -> str:
    if isinstance(node, tuple) and node[0] == "str":
        s = node[1].replace("\\", "\\\\").replace('"', '\\"')
        return f'"{s}"'
    if isinstance(node, str):
        return node
    # Short flat lists stay on one line
    if not any(isinstance(x, list) for x in node):
        return "(" + " ".join(fmt_sexp(x) for x in node) + ")"
    pad = "\t" * indent
    inner_pad = "\t" * (indent + 1)
    head = fmt_sexp(node[0])
    parts = [f"({head}"]
    rest_start = 1
    while rest_start < len(node) and not isinstance(node[rest_start], list):
        parts[0] += " " + fmt_sexp(node[rest_start])
        rest_start += 1
    for item in node[rest_start:]:
        parts.append(inner_pad + fmt_sexp(item, indent + 1))
    return "\n".join(parts) + f"\n{pad})"


def load_footprint(
    rel_path: str,
    ref: str,
    val: str,
    x_mm: float,
    y_mm: float,
    rot_deg: float = 0.0,
    pad_nets: dict[str, tuple[int, str]] | None = None,
    layer: str = "F.Cu",
) -> str:
    raw = (FP_ROOT / rel_path).read_text()
    tree = parse_sexp(raw)
    lib_name = rel_path.replace(".kicad_mod", "").replace(".pretty/", ":")
    tree[1] = ("str", lib_name)

    # Remove existing version/generator/at/uuid/model/embedded metadata and set ours
    cleaned = [tree[0], tree[1]]
    cleaned.append(["layer", ("str", layer)])
    cleaned.append(["uuid", ("str", uid())])
    at_node = ["at", f"{CX + x_mm:.4f}", f"{CY + y_mm:.4f}"]
    if rot_deg:
        at_node.append(f"{rot_deg:g}")
    cleaned.append(at_node)

    for item in tree[2:]:
        if not isinstance(item, list) or not item:
            continue
        tag = item[0]
        if tag in ("version", "generator", "generator_version", "layer", "at", "uuid", "model"):
            continue
        if tag == "property" and len(item) >= 3:
            key = item[1][1] if isinstance(item[1], tuple) else item[1]
            if key == "Reference":
                item[2] = ("str", ref)
            elif key == "Value":
                item[2] = ("str", val)
            elif key in ("Datasheet", "Description"):
                continue
        if tag == "pad" and pad_nets:
            pnum = item[1][1] if isinstance(item[1], tuple) else item[1]
            if pnum in pad_nets:
                nid, nname = pad_nets[pnum]
                item.append(["net", str(nid), ("str", nname)])
        if tag == "pad":
            # KiCad .kicad_pcb stores absolute pad rotation on (at x y angle).
            if rot_deg:
                for sub in item[2:]:
                    if isinstance(sub, list) and sub[0] == "at":
                        pr = float(sub[3]) if len(sub) > 3 else 0.0
                        nr = (pr + rot_deg) % 360.0
                        if len(sub) > 3:
                            sub[3] = f"{nr:g}"
                        else:
                            sub.append(f"{nr:g}")
                        break
            item.append(["uuid", ("str", uid())])
        cleaned.append(item)

    return fmt_sexp(cleaned, 1)


def get_pad_abs_xy(fp_sexp_text: str) -> dict[str, tuple[float, float]]:
    """Return absolute board (x, y) for each pad center in a formatted footprint."""
    tree = parse_sexp(fp_sexp_text)
    fx = fy = frot = 0.0
    for item in tree[2:]:
        if isinstance(item, list) and item[0] == "at":
            fx, fy = float(item[1]), float(item[2])
            frot = float(item[3]) if len(item) > 3 else 0.0
            break
    # KiCad footprint rotation is CCW on screen (Y-down -> mathematical angle negated)
    ang = math.radians(-frot)
    ca, sa = math.cos(ang), math.sin(ang)
    pads = {}
    for item in tree[2:]:
        if isinstance(item, list) and item[0] == "pad":
            pnum = item[1][1] if isinstance(item[1], tuple) else item[1]
            for sub in item[2:]:
                if isinstance(sub, list) and sub[0] == "at":
                    px, py = float(sub[1]), float(sub[2])
                    ax = fx + px * ca - py * sa
                    ay = fy + px * sa + py * ca
                    pads.setdefault(pnum, (ax, ay))
                    break
    return pads


def custom_bgs12wn6_fp(
    ref: str,
    val: str,
    x_mm: float,
    y_mm: float,
    rot_deg: float,
    pad_nets: dict[str, tuple[int, str]],
) -> str:
    """Custom 1.1x1.1 mm TSNP-6 concept envelope footprint for BGS12WN6 SPDT."""
    ax, ay = CX + x_mm, CY + y_mm
    rot_s = f" {rot_deg:g}" if rot_deg else ""
    pads_def = [
        ("1", -0.35, -0.38, "RF1"),
        ("2", 0.00, -0.38, "GND"),
        ("3", 0.35, -0.38, "RF2"),
        ("4", 0.35, 0.38, "CTRL"),
        ("5", 0.00, 0.38, "VDD"),
        ("6", -0.35, 0.38, "RFC"),
    ]
    lines = [
        f'\t(footprint "SAWAIZ:BGS12WN6_TSNP-6_1.1x1.1mm"',
        f'\t\t(layer "F.Cu")',
        f'\t\t(uuid "{uid()}")',
        f'\t\t(at {ax:.4f} {ay:.4f}{rot_s})',
        f'\t\t(property "Reference" "{ref}" (at 0 -1.35 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 0.7 0.7) (thickness 0.12))))',
        f'\t\t(property "Value" "{val}" (at 0 1.35 0) (layer "F.Fab") (uuid "{uid()}") (effects (font (size 0.6 0.6) (thickness 0.1))))',
        f'\t\t(attr smd)',
        f'\t\t(fp_rect (start -0.55 -0.55) (end 0.55 0.55) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab") (uuid "{uid()}"))',
        f'\t\t(fp_rect (start -0.75 -0.75) (end 0.75 0.75) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd") (uuid "{uid()}"))',
    ]
    for pnum, px, py, _ in pads_def:
        net_clause = ""
        if pnum in pad_nets:
            nid, nname = pad_nets[pnum]
            net_clause = f' (net {nid} "{nname}")'
        lines.append(
            f'\t\t(pad "{pnum}" smd rect (at {px:.3f} {py:.3f}) (size 0.22 0.32) '
            f'(layers "F.Cu" "F.Mask" "F.Paste"){net_clause} (uuid "{uid()}"))'
        )
    lines.append("\t)")
    return "\n".join(lines)


def hex_vertices(af_mm: float, cx: float = CX, cy: float = CY) -> list[tuple[float, float]]:
    """Pointy-top hexagon vertices matching sawaiz_c5_60_desktop.py (flats at +/-af/2)."""
    rc = af_mm / math.sqrt(3.0)
    return [
        (cx + af_mm / 2, cy - rc / 2),
        (cx, cy - rc),
        (cx - af_mm / 2, cy - rc / 2),
        (cx - af_mm / 2, cy + rc / 2),
        (cx, cy + rc),
        (cx + af_mm / 2, cy + rc / 2),
    ]


def poly_lines_sexp(pts: list[tuple[float, float]], layer: str, width: float = 0.12) -> str:
    out = []
    for a, b in zip(pts, pts[1:] + pts[:1]):
        out.append(
            f'\t(gr_line (start {a[0]:.4f} {a[1]:.4f}) (end {b[0]:.4f} {b[1]:.4f}) '
            f'(stroke (width {width}) (type solid)) (layer "{layer}") (uuid "{uid()}"))'
        )
    return "\n".join(out)


def gr_poly_sexp(pts: list[tuple[float, float]], layer: str, width: float = 0.0) -> str:
    pts_s = " ".join(f"(xy {x:.4f} {y:.4f})" for x, y in pts)
    return (
        f'\t(gr_poly (pts {pts_s}) (stroke (width {width}) (type solid)) '
        f'(fill yes) (layer "{layer}") (uuid "{uid()}"))'
    )


def gr_text_sexp(text: str, x_mm: float, y_mm: float, layer: str = "F.SilkS", size: float = 0.9) -> str:
    esc = text.replace('"', '\\"')
    mirror = " (justify mirror)" if layer.startswith("B.") else ""
    return (
        f'\t(gr_text "{esc}" (at {CX + x_mm:.4f} {CY + y_mm:.4f} 0) (layer "{layer}") '
        f'(uuid "{uid()}") (effects (font (size {size} {size}) (thickness {max(0.12, size * 0.16):.2f})){mirror}))'
    )


def segment_sexp(p1: tuple[float, float], p2: tuple[float, float], width: float, layer: str, net_id: int) -> str:
    return (
        f'\t(segment (start {p1[0]:.4f} {p1[1]:.4f}) (end {p2[0]:.4f} {p2[1]:.4f}) '
        f'(width {width:.3f}) (layer "{layer}") (net {net_id}) (uuid "{uid()}"))'
    )


def via_sexp(x: float, y: float, size: float, drill: float, net_id: int) -> str:
    return (
        f'\t(via (at {x:.4f} {y:.4f}) (size {size:.3f}) (drill {drill:.3f}) '
        f'(layers "F.Cu" "B.Cu") (net {net_id}) (uuid "{uid()}"))'
    )


def zone_hex_sexp(
    pts: list[tuple[float, float]],
    layer: str,
    net_id: int,
    net_name: str,
    name: str,
    clearance: float = 0.2,
    min_thick: float = 0.15,
) -> str:
    pts_s = " ".join(f"(xy {x:.4f} {y:.4f})" for x, y in pts)
    return f"""\t(zone (net {net_id}) (net_name "{net_name}") (layer "{layer}") (uuid "{uid()}")
\t\t(name "{name}")
\t\t(hatch edge 0.5)
\t\t(connect_pads (clearance {clearance}))
\t\t(min_thickness {min_thick})
\t\t(fill yes (thermal_gap 0.3) (thermal_bridge_width 0.35))
\t\t(polygon (pts {pts_s}))
\t)"""


def keepout_hex_sexp(pts: list[tuple[float, float]], layers: list[str], name: str) -> str:
    pts_s = " ".join(f"(xy {x:.4f} {y:.4f})" for x, y in pts)
    layers_s = " ".join(f'"{l}"' for l in layers)
    return f"""\t(zone (net 0) (net_name "") (layers {layers_s}) (uuid "{uid()}")
\t\t(name "{name}")
\t\t(hatch edge 0.5)
\t\t(keepout (tracks allowed) (vias allowed) (pads allowed) (copperpour not_allowed) (footprints allowed))
\t\t(polygon (pts {pts_s}))
\t)"""


def build_pcb() -> str:
    nets = [
        (0, ""),
        (1, "GND"),
        (2, "3V3"),
        (3, "VDD_SPI"),
        (4, "SPI_CS0"),
        (5, "SPI_Q_IO1"),
        (6, "SPI_WP_IO2"),
        (7, "SPI_HD_IO3"),
        (8, "SPI_CLK"),
        (9, "SPI_D_IO0"),
        (10, "ANT_2G"),
        (11, "ANT_5G"),
        (12, "RF_2G_H"),
        (13, "RF_2G_V"),
        (14, "RF_5G_H"),
        (15, "RF_5G_V"),
        (16, "XTAL_P"),
        (17, "XTAL_N"),
        (18, "USB_DP"),
        (19, "USB_DN"),
        (20, "VBUS"),
    ]
    net_map = {name: nid for nid, name in nets}

    # Note: ESP32-C5HR8 QFN48 pins 26-31 are mapped provisionally as the SPI
    # flash bus (pending datasheet v1.5 PDF check).
    u1_nets = {
        "26": (net_map["SPI_Q_IO1"], "SPI_Q_IO1"),
        "27": (net_map["SPI_WP_IO2"], "SPI_WP_IO2"),
        "28": (net_map["VDD_SPI"], "VDD_SPI"),
        "29": (net_map["SPI_HD_IO3"], "SPI_HD_IO3"),
        "30": (net_map["SPI_CLK"], "SPI_CLK"),
        "31": (net_map["SPI_D_IO0"], "SPI_D_IO0"),
        "25": (net_map["SPI_CS0"], "SPI_CS0"),
        "42": (net_map["ANT_2G"], "ANT_2G"),
        "48": (net_map["ANT_5G"], "ANT_5G"),
        "49": (net_map["GND"], "GND"),
    }
    # GD25Q128ESIG SOP-8 208-mil pinout (confirmed)
    u2_nets = {
        "1": (net_map["SPI_CS0"], "SPI_CS0"),
        "2": (net_map["SPI_Q_IO1"], "SPI_Q_IO1"),
        "3": (net_map["SPI_WP_IO2"], "SPI_WP_IO2"),
        "4": (net_map["GND"], "GND"),
        "5": (net_map["SPI_D_IO0"], "SPI_D_IO0"),
        "6": (net_map["SPI_CLK"], "SPI_CLK"),
        "7": (net_map["SPI_HD_IO3"], "SPI_HD_IO3"),
        "8": (net_map["VDD_SPI"], "VDD_SPI"),
    }

    footprints = []
    # U1: ESP32-C5HR8-V1.2 (QFN48 6x6mm, 8 MB PSRAM, no in-package flash)
    # Rotated -90 deg so QFN48 pins 25-31 face down toward U2 flash.
    fp_u1 = load_footprint(
        "Package_DFN_QFN.pretty/QFN-48-1EP_6x6mm_P0.4mm_EP4.2x4.2mm_ThermalVias.kicad_mod",
        "U1", "ESP32-C5HR8-V1.2", 22.2, 0.0, -90.0, u1_nets,
    )
    footprints.append(fp_u1)
    u1_pads = get_pad_abs_xy(fp_u1)

    # U2: GD25Q128ESIG 16 MB external QIO flash (208-mil SOIC-8 5.3x5.3mm, 8.8mm pad span)
    # Rotated 90 deg at (22.2, +10.2) so pins 8,7,6,5 sit on the top row facing U1.
    fp_u2 = load_footprint(
        "Package_SO.pretty/SOIC-8_5.3x5.3mm_P1.27mm.kicad_mod",
        "U2", "GD25Q128ESIG_16MB", 22.2, 10.2, 90.0, u2_nets,
    )
    footprints.append(fp_u2)
    u2_pads = get_pad_abs_xy(fp_u2)

    # Flash decoupling caps right beside U2 pin 8 (VDD_SPI) and U1
    fp_c1 = load_footprint(
        "Capacitor_SMD.pretty/C_0402_1005Metric.kicad_mod",
        "C1", "1uF_VDD_SPI", 18.0, 6.6, 180.0,
        {"1": (net_map["VDD_SPI"], "VDD_SPI"), "2": (net_map["GND"], "GND")},
    )
    fp_c2 = load_footprint(
        "Capacitor_SMD.pretty/C_0402_1005Metric.kicad_mod",
        "C2", "100nF_FLASH", 16.2, 10.2, 90.0,
        {"1": (net_map["VDD_SPI"], "VDD_SPI"), "2": (net_map["GND"], "GND")},
    )
    fp_c3 = load_footprint(
        "Capacitor_SMD.pretty/C_0402_1005Metric.kicad_mod",
        "C3", "100nF_3V3", 27.2, -1.6, 90.0,
        {"1": (net_map["3V3"], "3V3"), "2": (net_map["GND"], "GND")},
    )
    footprints.extend([fp_c1, fp_c2, fp_c3])

    # Y1: 48 MHz 3225 crystal placeholder + load caps (C5 requires 48 MHz)
    fp_y1 = load_footprint(
        "Crystal.pretty/Crystal_SMD_3225-4Pin_3.2x2.5mm.kicad_mod",
        "Y1", "48MHz_3225_TBD", 22.2, -7.8, 0.0,
        {"1": (net_map["XTAL_P"], "XTAL_P"), "2": (net_map["GND"], "GND"),
         "3": (net_map["XTAL_N"], "XTAL_N"), "4": (net_map["GND"], "GND")},
    )
    fp_c40 = load_footprint(
        "Capacitor_SMD.pretty/C_0402_1005Metric.kicad_mod",
        "C40", "12pF_C0G_TBD", 18.8, -7.8, 90.0,
        {"1": (net_map["XTAL_P"], "XTAL_P"), "2": (net_map["GND"], "GND")},
    )
    fp_c41 = load_footprint(
        "Capacitor_SMD.pretty/C_0402_1005Metric.kicad_mod",
        "C41", "12pF_C0G_TBD", 25.6, -7.8, 90.0,
        {"1": (net_map["XTAL_N"], "XTAL_N"), "2": (net_map["GND"], "GND")},
    )
    footprints.extend([fp_y1, fp_c40, fp_c41])

    # U3: MMC5983MA 3-axis magnetometer at top annulus (KiCad y = -23.5)
    fp_u3 = load_footprint(
        "Package_LGA.pretty/LGA-16_3x3mm_P0.5mm.kicad_mod",
        "U3", "MMC5983MA", 0.0, -23.5, 0.0,
        {"1": (net_map["3V3"], "3V3"), "9": (net_map["GND"], "GND")},
    )
    footprints.append(fp_u3)

    # U4: H-bridge concept envelope at left annulus (-20.0, 0)
    fp_u4 = load_footprint(
        "Package_SO.pretty/SOIC-8_3.9x4.9mm_P1.27mm.kicad_mod",
        "U4", "TC118S_DRV8837_TBD", -20.0, 0.0, 0.0,
        {"1": (net_map["GND"], "GND"), "8": (net_map["VBUS"], "VBUS")},
    )
    footprints.append(fp_u4)

    # U5/U6: BGS12WN6 SPDT switches (concept 1.1x1.1mm TSNP-6, NO CAL throw)
    fp_u5 = custom_bgs12wn6_fp(
        "U5", "BGS12WN6_2G", 15.2, 3.2, 0.0,
        {"1": (net_map["RF_2G_H"], "RF_2G_H"), "2": (net_map["GND"], "GND"),
         "3": (net_map["RF_2G_V"], "RF_2G_V"), "6": (net_map["ANT_2G"], "ANT_2G")},
    )
    fp_u6 = custom_bgs12wn6_fp(
        "U6", "BGS12WN6_5G", 15.2, -6.2, 0.0,
        {"1": (net_map["RF_5G_H"], "RF_5G_H"), "2": (net_map["GND"], "GND"),
         "3": (net_map["RF_5G_V"], "RF_5G_V"), "6": (net_map["ANT_5G"], "ANT_5G")},
    )
    footprints.extend([fp_u5, fp_u6])

    # J1: USB-C receptacle, tangent orientation at bottom rear (KiCad y = +22.5)
    fp_j1 = load_footprint(
        "Connector_USB.pretty/USB_C_Receptacle_G-Switch_GT-USB-7010ASV.kicad_mod",
        "J1", "USB_C_TANGENT", 0.0, 22.5, 90.0,
        {"A1": (net_map["GND"], "GND"), "B12": (net_map["GND"], "GND"),
         "A12": (net_map["GND"], "GND"), "B1": (net_map["GND"], "GND"),
         "A4": (net_map["VBUS"], "VBUS"), "B9": (net_map["VBUS"], "VBUS"),
         "A9": (net_map["VBUS"], "VBUS"), "B4": (net_map["VBUS"], "VBUS"),
         "S1": (net_map["GND"], "GND"), "SH": (net_map["GND"], "GND")},
    )
    footprints.append(fp_j1)

    # Graphics: 60 mm hex Edge.Cuts, 13 mm hex 5.8 GHz driven patch on B.Cu
    edge_pts = hex_vertices(PCB_AF)
    patch_pts = hex_vertices(PATCH_AF)
    keepout_pts = hex_vertices(PATCH_KEEPOUT_AF)
    outer_img_pts = hex_vertices(IMAGE_PLANE_OUTER_AF)
    # Slightly inset In1.Cu ground plane inside 60 mm hex
    in1_pts = hex_vertices(PCB_AF - 1.2)

    # Concept QIO flash routing: U1 rotated -90 deg has pins 25..31 along the bottom
    # edge facing U2; strictly monotonic left-to-right on both top (28-31 -> 8,7,6,5)
    # and bottom (25-27 -> 1,2,3) rows -> ZERO crossings, ZERO shorts!
    tracks = []
    c1_pads = get_pad_abs_xy(fp_c1)
    c2_pads = get_pad_abs_xy(fp_c2)
    # Direct F.Cu top-row bus (all 4 monotonic left-to-right, no vias)
    top_bus = [
        ("28", "8", "VDD_SPI", 0.22, CY + 5.60),
        ("29", "7", "SPI_HD_IO3", 0.14, CY + 5.25),
        ("30", "6", "SPI_CLK", 0.14, CY + 4.90),
        ("31", "5", "SPI_D_IO0", 0.14, CY + 4.55),
    ]
    for p1_name, p2_name, nname, w, mid_y in top_bus:
        a, b = u1_pads[p1_name], u2_pads[p2_name]
        nid = net_map[nname]
        tracks.append(segment_sexp(a, (a[0], mid_y), w, "F.Cu", nid))
        tracks.append(segment_sexp((a[0], mid_y), (b[0], mid_y), w, "F.Cu", nid))
        tracks.append(segment_sexp((b[0], mid_y), b, w, "F.Cu", nid))

    # Bottom-row QIO signals (25->1, 26->2, 27->3) staggered straight south via In2.Cu
    in2_bus = [
        ("25", "1", "SPI_CS0", 0.14, CX + 19.30, CY + 3.95, CY + 15.20),
        ("26", "2", "SPI_Q_IO1", 0.14, CX + 19.95, CY + 4.45, CY + 15.20),
        ("27", "3", "SPI_WP_IO2", 0.14, CX + 20.55, CY + 3.95, CY + 15.20),
    ]
    for p1_name, p2_name, nname, w, vx, vy_top, vy_bot in in2_bus:
        a, b = u1_pads[p1_name], u2_pads[p2_name]
        nid = net_map[nname]
        tracks.append(segment_sexp(a, (vx, vy_top), w, "F.Cu", nid))
        tracks.append(via_sexp(vx, vy_top, 0.45, 0.25, nid))
        tracks.append(segment_sexp((vx, vy_top), (vx, vy_bot - 1.0), w, "In2.Cu", nid))
        tracks.append(segment_sexp((vx, vy_bot - 1.0), (b[0], vy_bot), w, "In2.Cu", nid))
        tracks.append(via_sexp(b[0], vy_bot, 0.45, 0.25, nid))
        tracks.append(segment_sexp((b[0], vy_bot), b, w, "F.Cu", nid))

    # Decoupling stubs: C1 (1uF VDD_SPI) directly into U2 pin 8; GND vias well clear
    tracks.append(segment_sexp(c1_pads["1"], u2_pads["8"], 0.22, "F.Cu", net_map["VDD_SPI"]))
    tracks.append(via_sexp(c1_pads["2"][0] - 0.85, c1_pads["2"][1], 0.48, 0.25, net_map["GND"]))
    tracks.append(segment_sexp(c1_pads["2"], (c1_pads["2"][0] - 0.85, c1_pads["2"][1]), 0.2, "F.Cu", net_map["GND"]))
    tracks.append(via_sexp(c2_pads["2"][0] - 0.85, c2_pads["2"][1], 0.48, 0.25, net_map["GND"]))
    tracks.append(segment_sexp(c2_pads["2"], (c2_pads["2"][0] - 0.85, c2_pads["2"][1]), 0.2, "F.Cu", net_map["GND"]))
    tracks.append(via_sexp(u2_pads["4"][0] + 0.95, u2_pads["4"][1] + 1.0, 0.48, 0.25, net_map["GND"]))
    tracks.append(segment_sexp(u2_pads["4"], (u2_pads["4"][0] + 0.95, u2_pads["4"][1] + 1.0), 0.2, "F.Cu", net_map["GND"]))

    # RF concept feed vias (0.3 mm drill matching repo 0e13935 rule!)
    feed_vias = [
        # 5.8 GHz patch probes inside central aperture
        via_sexp(CX + 3.0, CY + 0.0, 0.65, 0.3, net_map["RF_5G_H"]),
        via_sexp(CX + 0.0, CY - 3.0, 0.65, 0.3, net_map["RF_5G_V"]),
        # 2.4 GHz ring feed post transitions to suspended carrier
        via_sexp(CX + 16.0, CY + 0.0, 1.0, 0.5, net_map["RF_2G_H"]),
        via_sexp(CX + 0.0, CY - 16.0, 1.0, 0.5, net_map["RF_2G_V"]),
    ]

    texts = [
        gr_text_sexp("SAWAIZ A16 60mm C5HR8+16MB", 0.0, -18.5, "F.SilkS", 1.0),
        gr_text_sexp("CONCEPT ONLY - NO ERC / NO CAL THROW", 0.0, -13.0, "F.SilkS", 0.72),
        gr_text_sexp("QIO PINS PROVISIONAL (DS v1.5)", 11.5, 17.2, "F.SilkS", 0.7),
        gr_text_sexp("5.8GHz 13mm PATCH (B.Cu)", 0.0, -10.5, "B.SilkS", 0.85),
        gr_text_sexp("RING IMAGE GND (CLR UNDER COILS)", 0.0, 14.2, "B.SilkS", 0.75),
        gr_text_sexp("2G-H", 13.8, 0.0, "F.SilkS", 0.7),
        gr_text_sexp("2G-V", 0.0, -15.0, "F.SilkS", 0.7),
    ]

    # Coil keepout note on F.Fab / Margin showing 45.46 mm RX inner boundary
    rx_inner_pts = hex_vertices(45.46)
    zones = [
        zone_hex_sexp(in1_pts, "In1.Cu", net_map["GND"], "GND", "In1_GND_Plane"),
        zone_hex_sexp(outer_img_pts, "B.Cu", net_map["GND"], "GND", "BCu_RingImage_GND"),
        keepout_hex_sexp(keepout_pts, ["In2.Cu", "B.Cu"], "Patch5G_Clearance_Keepout"),
    ]

    nets_block = "\n".join(f'\t(net {nid} "{nname}")' for nid, nname in nets)
    pcb = f"""(kicad_pcb
\t(version 20260206)
\t(generator "sawaiz_c5_60_hr8_pcb")
\t(generator_version "10.0")
\t(general
\t\t(thickness 1.6)
\t\t(legacy_teardrops no)
\t)
\t(paper "A4")
\t(title_block
\t\t(title "SAWAIZ A16 60mm Active Board - ESP32-C5HR8 + 16MB QIO Flash")
\t\t(date "2026-12-28")
\t\t(rev "0.1-concept")
\t\t(comment 1 "CONCEPT LAYOUT: no schematic/ERC; verify C5HR8 QFN48 pinout vs datasheet v1.5")
\t\t(comment 2 "BGS12WN6 SPDTs have no CAL throw; matching & feed transitions unresolved")
\t)
\t(layers
\t\t(0 "F.Cu" signal)
\t\t(4 "In1.Cu" power)
\t\t(6 "In2.Cu" signal)
\t\t(2 "B.Cu" signal)
\t\t(13 "F.Paste" user)
\t\t(15 "B.Paste" user)
\t\t(5 "F.SilkS" user "f.silkscreen")
\t\t(7 "B.SilkS" user "b.silkscreen")
\t\t(1 "F.Mask" user)
\t\t(3 "B.Mask" user)
\t\t(25 "Edge.Cuts" user)
\t\t(27 "Margin" user)
\t\t(31 "F.CrtYd" user "F.Courtyard")
\t\t(29 "B.CrtYd" user "B.Courtyard")
\t\t(35 "F.Fab" user)
\t)
\t(setup
\t\t(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))
\t\t\t(layer "F.Paste" (type "Top Solder Paste"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 1" (type "prepreg") (thickness 0.2104) (material "FR4 7628") (epsilon_r 4.4))
\t\t\t(layer "In1.Cu" (type "copper") (thickness 0.0175))
\t\t\t(layer "dielectric 2" (type "core") (thickness 1.065) (material "FR4") (epsilon_r 4.4))
\t\t\t(layer "In2.Cu" (type "copper") (thickness 0.0175))
\t\t\t(layer "dielectric 3" (type "prepreg") (thickness 0.2104) (material "FR4 7628") (epsilon_r 4.4))
\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))
\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))
\t\t\t(copper_finish "ENIG")
\t\t\t(dielectric_constraints no)
\t\t)
\t\t(pad_to_mask_clearance 0)
\t\t(allow_soldermask_bridges_in_footprints no)
\t\t(pcbplotparams
\t\t\t(layerselection 0x00000000_00000000_55555555_5755f5ff)
\t\t\t(plot_on_all_layers_selection 0x00000000_00000000_00000000_00000000)
\t\t\t(disableapertmacros no)
\t\t\t(usegerberextensions no)
\t\t\t(usegerberattributes yes)
\t\t\t(usegerberadvancedattributes yes)
\t\t\t(creategerberjobfile yes)
\t\t\t(mode 1)
\t\t\t(useauxorigin no)
\t\t)
\t)
{nets_block}
{chr(10).join(footprints)}
{poly_lines_sexp(edge_pts, "Edge.Cuts", 0.15)}
{poly_lines_sexp(rx_inner_pts, "F.Fab", 0.1)}
{gr_poly_sexp(patch_pts, "B.Cu", 0.0)}
{chr(10).join(texts)}
{chr(10).join(tracks)}
{chr(10).join(feed_vias)}
{chr(10).join(zones)}
)
"""
    return pcb


def main() -> None:
    pcb_text = build_pcb()
    OUT_PCB.write_text(pcb_text)
    print(f"wrote {OUT_PCB} ({OUT_PCB.stat().st_size} bytes)")

    # Run KiCad DRC with zone refill and save filled board
    drc_cmd = [
        str(KICAD_CLI), "pcb", "drc",
        "--refill-zones", "--save-board",
        "--format", "report", "--units", "mm",
        "--output", str(OUT_DRC),
        str(OUT_PCB),
    ]
    subprocess.run(drc_cmd, check=False)
    subprocess.run([
        str(KICAD_CLI), "pcb", "drc",
        "--format", "json", "--units", "mm",
        "--output", str(OUT_DRC_JSON),
        str(OUT_PCB),
    ], check=False)

    # Export SVG and top/bottom 3D renders
    subprocess.run([
        str(KICAD_CLI), "pcb", "export", "svg",
        "--layers", "F.Cu,B.Cu,F.SilkS,B.SilkS,Edge.Cuts",
        "--page-size-mode", "2",
        "--output", str(OUT_SVG),
        str(OUT_PCB),
    ], check=False)
    OUT_PNG_FRONT.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        str(KICAD_CLI), "pcb", "render",
        "--side", "top", "--width", "1200", "--height", "900",
        "--output", str(OUT_PNG_FRONT),
        str(OUT_PCB),
    ], check=False)
    subprocess.run([
        str(KICAD_CLI), "pcb", "render",
        "--side", "bottom", "--width", "1200", "--height", "900",
        "--output", str(OUT_PNG_BACK),
        str(OUT_PCB),
    ], check=False)
    print("DRC report:", OUT_DRC)


if __name__ == "__main__":
    main()
