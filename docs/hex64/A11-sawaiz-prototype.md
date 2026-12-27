# A11 — SAWAIZ prototype baseline: one 64-node ring with the full magnetic front end

> **Superseded for the selected desktop build (27 December 2026):** the C5 16-node desktop with the dedicated 5.8 GHz patch is now the selected prototype; see [A12](A12-c5-desktop.md). This C3 64-node one-ring remains the larger scale-up geometry and retains its own CAD/renders/analysis.

**Decision (27 December 2026):** go with the SAWAIZ 64-module, 60 mm-module size, keep the already-optimised two-feed RF patch stack, and add the full magnetic front end. The first physical build is **one 64-node ring**, not the 23-row stack. Additional rings are deferred until the one-ring electrical and magnetic bring-up is done. The earlier **A1b 48-node, 23-row** geometry and its imaging results remain the last completed RF/array baseline, but they are no longer the selected build geometry.

**Status:** concept CAD/renders and analytical planning only. No SAWAIZ PCB layout, schematic/ERC, RF full-wave, magnetic model, bench measurement or fabricated ring exists yet. The magnetic parts in the CAD are envelopes; their routing, layer assignment, current limit, ground-plane eddy-current behaviour and magnetometer isolation are still open. See [A10](A10-sawaiz-review.md) for the supporting review and the [supplied update](SAWAIZ-update-2026-12-27.md).

## 1. Geometry and RF stack

| Property | SAWAIZ prototype | Previous A1b |
|---|---:|---:|
| Modules per ring | **64** | 48 |
| Rings in this build | **1** | 23 |
| Module across flats | 60 mm | 60 mm |
| PCB across flats | 56 mm | 56 mm |
| Driven / passive patch | 31.1 / 31.1 mm hex | 31.1 / 31.1 mm hex |
| Ring radius, module centres | **610.664 mm** (diameter 1,221.328 mm) | 457.712 mm (diameter 915.4 mm) |
| Future row pitch / alternate-row offset | 51.9615 mm / 2.8125° | 51.9615 mm / half pitch |
| Nodes now | **64** | 1,104 |

The RF part retains the existing optimised two-feed hex patch stack, the 4-layer flipped JLC04161H-7628 construction and the BGS13SN8 switch with its two feed throws plus CAL. No new antenna geometry or SPDT-only calibration redesign is made in this pass. The update's SPDT is treated as the two-feed selection function; retaining the third CAL throw does not change the antenna.

This is a one-ring prototype, so it has **no elevation resolution**. The scalar model's horizontal PSF is **32.1 mm FWHM** (equal two-target split 54 mm). A stacked 64 × 23 ring would give about 35.8 mm horizontal / 49.4 mm vertical FWHM, not the 40 mm vertical target. For reference, the scalar tradeoff for 64-node rings is:

| Rings | Nodes | Horizontal FWHM | Vertical FWHM | Vertical / horizontal two-target split |
|---:|---:|---:|---:|---:|
| 1 | 64 | 32.1 mm | not defined | — |
| 23 | 1,472 | 35.8 mm | 49.4 mm | 82 / 60 mm |
| 31 | 1,984 | 38.2 mm | 41.1 mm | 68 / 64 mm |
| 33 | 2,112 | 38.8 mm | 39.7 mm | 66 / 66 mm |
| 35 | 2,240 | 39.4 mm | 38.5 mm | 64 / 66 mm |

The 33-ring row is the first of these that brings both axes under 40 mm. It is **not** part of this build. A 10 mm voxel grid would still be a display/sampling choice, not the resolution.

## 2. Magnetic front end added to every node

The CAD adds the following envelopes to the 60 mm module:

- **MMC5983MA** 3-axis magnetometer, 3 × 3 × 1 mm, on the outward/radio face near the top of the module (`x = 0`, `z = +24 mm`).
- **TC118S H-bridge candidate** (DRV8837 alternative), 4.9 × 3.9 × 1.55 mm, on the outward face (`x = −20 mm`, `z = 0`). The costed part is the TC118S; the DRV8837 is the lower-resistance, better-protected alternative.
- **Three-turn perimeter TX coil** around the passive-board annulus.
- **One-turn and five-turn pickup loops** concentric with the TX coil on the same target-facing face.

The loops in the CAD are closed concept envelopes. They do **not** yet have vias, leads, a defined layer stack, a ground-cut strategy or a current return path. The TX coil field, eddy currents in the RF ground planes and the effect on the patch match have not been simulated. The magnetometer and H-bridge envelopes therefore show where the hardware is intended to go, not a finished placement/routing.

The A10 issues remain mandatory gates:

- **Pins/ADC:** the current A1b draft uses GPIO0/1 for the switch control and GPIO2 for strapping. Only GPIO3/4 (ADC1 channels 3/4) are free ADC1 channels; GPIO5 is the single ADC2 channel and cannot be relied on with Wi-Fi. The full front end needs a new pin plan and a one-node schematic. The magnetometer needs two I²C pins; the bridge needs its control pins; pickup loops and a TX-current shunt need ADC1 inputs.
- **Current limit:** neither TC118S nor DRV8837 is a current source. At 5 V a low-resistance three-turn loop can draw much more than 100 mA. A series resistance/inductance, PWM/current loop, flyback path and shunt/gain stage must be designed and tested.
- **Power:** 64 nodes each at 100 mA continuous coil current would be 6.4 A / 32 W at 5 V before electronics and hub losses. Pulses or grouped excitation reduce the average but need a defined duty cycle and hub supply.
- **Noise/sensitivity:** the 0.4 mG (40 nT) magnetometer noise is at the 50 Hz bandwidth setting; at the faster settings it is higher. The 20 kHz experiment must use the pickup-loop/ADC path, not the MMC5983MA. The update's 0.56 nT at 600 mm example is far below single-sample noise; the direct and target fields need to be measured on a short baseline before any imaging claim.
- **Calibration:** no amplifier is fitted in the concept (optional in the update); no magnetic model/calibration of offsets, orientation or temperature exists.

## 3. Data and timing for the one-ring prototype

Using the A8 **100–500 TX slots/s** envelope, with no switching, calibration, feed-settling or hub/backhaul time:

| Acquisition | One polarization | Two feeds at both ends (4 polarization combinations) |
|---|---:|---:|
| One WiFi channel (HT20 or HT40), 64 TX slots | 0.128–0.64 s | 0.512–2.56 s |
| 4 × HT20, 64 TX slots per channel | 0.512–2.56 s | 2.048–10.24 s |

The full 2 × 2 polarization set is sequential because each node has one RF chain and switches between its two feeds. It is not four simultaneous measurements.

The SAWAIZ update's data example is for **64 bins, 4 bytes per complex coefficient, ten scans/s**:

- one 64-node ring scan, four polarizations: **4,128,768 B**;
- per node: **64,512 B/scan**, or **5.16 Mbit/s** at 10 scans/s before protocol/timestamp/calibration/noise metadata;
- aggregate: **330.3 Mbit/s** for one ring at 10 scans/s.

Measured native formats are larger than that 64-bin budget: a 114-tone HT40 ring, complex32, four polarizations is about **14.7 MB per scan**, and the four-HT20 union is about **28.9 MB** per scan. The 64-bin figure is a compression proposal, not an achieved result. The existing A8 raw-IQ and A10 data-path caveats still apply.

## 4. Cost snapshot

The supplied CSV gives **$6.588 per node** and **$421.632 for 64 nodes** (the stated ~$422 ring). The magnetic sensor plus passives are $1.60/node, or **$102.40 per ring**; the TC118S plus bridge passives are $0.098/node. The cost includes the magnetometer, pickup/coil estimate and bridge but excludes hubs, cables, shipping, taxes, labour, optional amplifiers and (as itemised) extra PCB layers. The $0.000 coil line is incremental only; the $0.90 "remaining electronics" line must be reconciled with the USB-C/LDO/crystal/ESD details. See [A10 section 9](A10-sawaiz-review.md) and the [cost CSV](../manufacturing/sawaiz-estimated-costs-2026-12-27.csv).

The 33-ring resolution option above would be 2,112 nodes; at the same snapshot BOM that is roughly **$13.9k** before hubs/labour, and it is deliberately out of scope for the first build.

## 5. CAD, renders and reproduction

Files:

- [SAWAIZ ring SolidCraft](../../cad/SAWAIZ-ring.solidcraft) — one 64-node ring; 20 concept bodies per module (active/passive stack, housings, radio, selector, USB-C, magnetometer, H-bridge, three TX turns, one-turn and five-turn pickup loops).
- [SAWAIZ module SolidCraft](../../cad/SAWAIZ-module.solidcraft) — one module plus the USB-C cable.
- [CAD generator](../../cad/sawaiz_ring.py).
- [Blender render script](../../blender/sawaiz_renders.py).
- [Full-ring render](../../renders/sawaiz_ring.png), [rear module view](../../renders/sawaiz_module_rear.png), [magnetic/coil-side view](../../renders/sawaiz_module_front.png).
- [One-ring analytical summary](../../results/sawaiz/summary.json).

Commands:

```sh
.venv/bin/python cad/sawaiz_ring.py detail
.venv/bin/python cad/sawaiz_ring.py ring
.venv/bin/python sawaiz_analysis.py
blender -b -P blender/sawaiz_renders.py -- renders rear
blender -b -P blender/sawaiz_renders.py -- renders front
blender -b -P blender/sawaiz_renders.py -- renders ring
```

The renders were made locally with Blender 5.2.1 on Apple M3 Metal. They show the intended envelope arrangement; the front render removes the front housing to expose the coil/pickup rings, and the coil/pickup colours are not separate metals. The existing A1b active PCB and its DRC report remain historical and are **not** the SAWAIZ board. No SAWAIZ board file exists yet.

## 6. What remains before a ring can be built

1. **One-node electrical design:** import the magnetic parts into the schematic/BOM, allocate I²C, bridge-control and ADC1 pins, design the current limit/shunt/gain/filter and the coil return path, then run ERC/DRC on the 56 mm board. Keep the two-feed RF matching and CAL path intact.
2. **Magnetic/EM bench:** measure magnetometer offset/noise with USB, Wi-Fi and the bridge on; measure coil current, decay, heating and eddy-current pickup; compare direct field and target-induced change; decide whether the optional amplifier is required.
3. **RF full-wave/bench:** model and measure the two-feed patch with the coil/pickup copper and bridge present, comparing to the coil-free control. The existing P2 28.7 mm square full-wave result is not a HEX-stack validation.
4. **One-ring acquisition:** verify coherent phase reference, switching/calibration and compressed versus raw data on the 64-node ring. The ring hub/power/reference is still undesigned.
5. **Only then stack rings.** For ~40 mm vertical resolution at this diameter the scalar model points to 33 rings; that is a later, larger build.
