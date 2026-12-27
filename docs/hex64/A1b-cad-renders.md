# A1b — refined CAD, tangent USB-C and Blender renders

Status: **A1b is a historical baseline retained as the last completed 48-node reference**. The CAD, 3D assembly and renders are complete; the active PCB is still a draft and is **not orderable**. On 27 December 2026 the selected build moved to the **C5 16-node desktop ring** with the full magnetic front end; the C3 64-node one-ring is the retained scale-up; see [A12](A12-c5-desktop.md) and [A11](A11-sawaiz-prototype.md). No HEX full-wave solve or fabricated HEX hardware exists yet.

## Why A1b replaced the 52/48 mm A1

The A1 52 mm housing / 48 mm PCB target was abandoned for the physical build. The existing Mag60D radio-in-annulus placement (ESP32-C3, crystal/clock, BGS13SN8, passives, USB-C) needs the original **60 mm housing / 56 mm PCB** to fit the USB-C receptacle and the annulus radio. This costs about one-third more PCB/housing area than A1: PCB area rises from 1,995 to 2,715 mm² (+36%), housing area from 2,342 to 3,118 mm² (+33%). The 52 mm/48 mm option remains a cost target and is retained in [RingLab-HEX-A1.solidcraft](../../cad/RingLab-HEX-A1.solidcraft).

| Parameter | A1b |
|---|---:|
| Housing / PCB across flats | 60 mm / 56 mm |
| PCB thickness | 1.6 mm |
| Driven / passive patch | 31.1 mm / 31.1 mm across flats |
| Driven-to-passive copper gap | 6.0 mm |
| Feed probes | Two orthogonal slant feeds at ±45°, radius 8 mm |
| Nodes per ring / rows | 48 / 23 |
| Row pitch / alternating offset | 51.9615 mm / half a pitch |
| Row-centre span / housing envelope | 1.143 m / 1.212 m |
| Ring diameter (module centres) | 915.4 mm |
| Total nodes | 1,104 |
| Scalar PSF H / V | 38.1 mm / 41.3 mm |
| First equal two-target split V / H | 68 mm / 64 mm |

![A1b module cutaway](../../renders/hex_a1b_module_cutaway.png)

## USB-C placement and housing cutout

The connector no longer points out of a bottom edge. It sits on the **rear face** at module-relative **z = −24 mm** (KiCad y = −24 mm) and is rotated so its mating axis is **−X**, tangent to the ring. The cable can plug in from the side and be routed around the ring.

- Rear-housing cutout: x = −16.5 mm, z = −24 mm, about **6.5 × 8 × 10 mm**.
- The connector is the standard USB 2.0 power/data receptacle: VBUS/GND, CC1/CC2 with 5.1 kΩ Rd, D+/D−. The private reference/clock lines are not carried on normal USB-C.
- A five-segment cable and plug overmoulds are modelled in the detail assembly and used in the cutaway and sector renders.

## Local 40 MHz crystal fallback

For normal USB-C host/cable operation, A1b adds a local clock:

- **Y1** 3225 four-pin 40 MHz crystal at module-relative (23, −8), value `40 MHz 3225`.
- **C40 / C41** 0402 load capacitors at (19.8, −8) and (26.2, −8), annotated `15pF C0G 0402`.
- XP/XN routed to U1 pads 30 and 29; GND vias at the crystal and capacitor ground pads.
- Removed private-reference parts **U4, L21, L22, C21, C22, C14, C15** and the CLK± / RF± / REF tracks. The CAL network (R11–R13/C16) is retained.
- Confirm the selected crystal's specified load capacitance and adjust C40/C41 before fabrication; the current values are placeholders for the chosen 40 MHz part.

This is a **local fallback, not a coherent array reference**. Each local crystal has its own phase and drift. The shared clock/reference, controlled-length distribution and per-channel calibration must still come from the ring hub/backplane. The external-reference interface is removed from the current A1b board, so coherent operation is explicitly deferred. See [A2-coherent.md](A2-coherent.md) and [A4-usb-c.md](A4-usb-c.md).

## SolidCraft files

- [RingLab-HEX-A1b.solidcraft](../../cad/RingLab-HEX-A1b.solidcraft) — full 48 × 23 = 1,104-module ring, **9,936 bodies**. Every module has a USB-C receptacle body and rear-housing cutout.
- [RingLab-HEX-A1b-detail.solidcraft](../../cad/RingLab-HEX-A1b-detail.solidcraft) — one module with a five-segment **USB-C cable** and plug overmoulds.
- Generator: [hex_a1b_solidcraft.py](../../cad/hex_a1b_solidcraft.py). `detail` builds the module + cable; `12 11` builds the 23-row full ring.

The full ring assembly still lacks the hub/backplane, harness/pogo links and reference distribution.

## KiCad

- [HEX-A1b-active.kicad_pcb](../../cad/HEX-A1b-active.kicad_pcb) — 56 mm hex outline, 31.1 mm driven hex patch on B.Cu, radio in the annulus on F.Cu, In1 solid ground, In2 annulus routing, two PATCH feed vias at radius 8 mm / ±45°, local 40 MHz crystal, tangent USB-C.
- [hex-a1b-active.txt](../../cad/hex-a1b-active.txt) — latest DRC report.
- The existing [HEX-tile.kicad_pcb](../../cad/HEX-tile.kicad_pcb) and [HEX-passive.kicad_pcb](../../cad/HEX-passive.kicad_pcb) are 56 mm / 31.1 mm and **DRC clean (0 violations, 0 unconnected)**. They remain the antenna/passive coupons for A1b.

**Active-board DRC status: 19 violations, 19 unconnected pads — not orderable.** The current report shows:

- 13 copper-edge-clearance violations;
- 1 silkscreen edge-clearance and 1 silkscreen-over-copper violation;
- 3 dangling tracks and 1 dangling via;
- 19 unconnected pads: D+ ×2, D− ×2, CCA, CCB, VBUS ×4, GND ×7, 3V3 ×2.

The crystal XP/XN nets are routed and no longer appear as unconnected. Remaining work: route D+/D−, CC1/CC2, VBUS and GND to the USB-C connector; move the right-edge passives and old bottom-right VBUS track inward for hex-edge clearance; remove or route dangling copper; add an independent schematic/ERC; verify the crystal load capacitance, RF launches, switch loads, ground continuity, USB impedance/ESD and cable fit. The active board is **not orderable** until these are resolved.

## Blender on Chimera

All four final renders were produced headlessly on Chimera with Blender 5.1.1 and Cycles/OptiX on the RTX 3070:

- [Module cutaway](../../renders/hex_a1b_module_cutaway.png) — front quadrant cut away; passive stack/driven patch and the tangential USB-C plug/cable.
- [Exploded module](../../renders/hex_a1b_module_exploded.png) — front housing, passive stack, driven patch, active PCB, radio/switch, rear housing and USB-C.
- [Ring sector](../../renders/hex_a1b_ring_sector.png) — 8 nodes × 3 rows with a USB-C cable on one module.
- [Full ring](../../renders/hex_a1b_full_ring.png) — 48 nodes × 23 rows, 1,104 modules. The full-ring render scene omits the front/passive stack for tractability; the full SolidCraft has all 9,936 bodies.

Script: [hex_a1b_renders.py](../../blender/hex_a1b_renders.py). Command used:

```sh
# copy the script to Chimera, then:
"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe" -b -P hex_a1b_renders.py -- <output_dir> cutaway
# modes: detail, cutaway, exploded, sector, full
```

The cable is deliberately modelled on the detail/sector and cutaway scenes, not as 1,104 individual cables on the full ring.

## Still open

1. Finish the active-board USB interface routing, hex-edge clearances, dangling items and schematic/ERC; then DRC and bench coupons.
2. Design the ring hub/backplane: power, data, phase reference/clock distribution and calibration. Decide whether the production build keeps per-module USB-C or moves USB-C to the hub.
3. Full-wave validation of the 31.1/31.1/6 mm stack and two-probe feed with mesh convergence. A1b numbers are still analytical/mechanical.
4. The 60 mm module is larger than the 52 mm A1 cost target; the A1 assembly remains for comparison.

The root [README](../../README.md) has the full measurement summary, USB/IQ budget, power and sensor notes, LCSC parts snapshot and next steps.
