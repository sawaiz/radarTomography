# A16 — Ideal C5 unit cell: air-suspended 2.4 GHz ring, concentric 5.8 GHz patch and rim coils

> Historical revision. The shared CAD and render links now show [A20 RF-only](A20-rf-only.md). For matching original files use commit `166a780`.

**Decision:** **60 mm across-flats board / 64 mm housing is selected** as the A16 geometry, **16 nodes**, ESP32-C5 only, with the 2.4 GHz ring on a **required 0.8 mm suspended passive carrier** and the 5.8 GHz patch driven on the active board inside the ring aperture. The selected MCU is **ESP32-C5HR8-V1.2 with 8 MB in-package PSRAM plus a 16 MB GD25Q128ESIG external QIO flash**. The retained compact fallback is **56 mm board / 60 mm housing**; it fits the same RF apertures but must use a narrower RX trace for the magnetic coil, so it gives less magnetic signal. Both use the current housing rule of a 2 mm radial wall.

**Status:** the committed 60/64 selection has concept SolidCraft CAD and renders at the **328.05 mm single-ring, 64 mm pitch** values. The air-suspended ring has one openEMS validation; there is no combined dual-band plus housing/neighbours full-wave model, feed matching/transition design, TX/RX mutual-coupling solve or bench data. The supplied [60 mm PDF](SAWAIZ_60mm.pdf) is **not** adoptable as drawn. The previous 56/60 A12 design is retained as the compact historical baseline.

> **Working revision, 28 December 2026 — [A19](A19-working-a16-and-fullbody.md).** The CAD in the working tree adds a **second passive 2.4 GHz ring** and a two-piece PETG housing, and moves to **64.4 mm pitch / 362.844 mm module-centre diameter** for 16 nodes. A19 also records the isolated two-carrier tile pattern (2.44 GHz broadside at 8.51 dBi, but underconverged; 5.80 GHz peak 48° off the bore axis), the 16 × 8 and 32 × 8 synthetic evidence, the one-transmitter native chest32 check, and the 64 × 32 full-body planning estimate. This is a **working revision, not a frozen replacement selection**. The 328.05 mm figures, CAD notes, renders, equations and tests below remain the baseline they were computed for; they are not measurements of the new two-ring stack.

![Equation-first C5 unit: plan, exploded stack and ideal matched bandwidths](../../renders/sawaiz_A16_ideal_stack.png)

Files: [design summary](../../results/sawaiz_ideal_design/summary.json) · [openEMS validation data](../../results/sawaiz_ideal_design/openems_validation.json) · [raw processed openEMS curves](../../results/sawaiz_ideal_design/openems_curves.npz) · [openEMS simulation script](../../em/hex60/antenna_sim.py) · [figure generator](../../openems_validation_figures.py) · [design script](../../sawaiz_ideal_design.py) · [source PDF](SAWAIZ_60mm.pdf).

Selected CAD: [60/64 module](../../cad/SAWAIZ-C5-60-module.solidcraft) · [16-node ring](../../cad/SAWAIZ-C5-60-desktop.solidcraft) · [generator](../../cad/sawaiz_c5_60_desktop.py). Renders: [ring](../../renders/sawaiz_c5_60_desktop_ring.png) · [target-facing module](../../renders/sawaiz_c5_60_module_front.png) · [rear radio face](../../renders/sawaiz_c5_60_module_rear.png) · [suspended carrier RX face](../../renders/sawaiz_c5_60_carrier_rear.png). Blender script: [sawaiz_c5_60_renders.py](../../blender/sawaiz_c5_60_renders.py).

## 1. What the PDF got wrong and what it got right

The reference PDF is a useful antenna/coil cartoon, but three things do not survive a modal/vector check:

1. **The 42/22 ring on grounded FR4 is not a 2.4 GHz broadside antenna.** Its lowest pair is n=1 at **1.31/1.32 GHz**; the intended 2.59/2.60 GHz pair is **n=2**, whose on-axis radiation integral vanishes. The n=2 pair is not made broadside by feeding it. At 90° H/V feeds it is also effectively rank one. Do not scale the outer diameter to 46 mm and call that a 2.44 GHz broadside solution.
2. **Across-flats is twice the radial coordinate.** A radial TX/RX pitch of 0.54/0.32 mm is 1.08/0.64 mm in across-flats units; a radial copper width `trace` spans `±trace` in those units. With that convention the PDF's TX/RX envelopes have a **0.72 mm across-flats overlap**, requiring L1/L4, and its area gains are TX +18 % / RX +46 %. A correction that treated the pitch as `trace+gap` across flats was wrong and has been reverted.
3. **The 14 mm 5 GHz patch is a 5.39 GHz-class element on the 1.2906 mm FR4 stack**, not a 5.8 GHz patch. This design uses **13 mm at 5.79 GHz** and retains the A12 5.8 GHz band plan.

What the PDF got right: the **42/22 aperture** is useful, the central patch can sit in its 22 mm hole with 4.5 mm clearance to the 13 mm patch, and the rim is the right place for a larger TX/RX coil set. The ring's mode is fixed by **suspending it above the ground plane**, not by shrinking or enlarging it on grounded FR4.

## 2. Geometry

| Item | Signal-first | Compact fallback |
|---|---:|---:|
| Modules / rings | 16 / 1 | 16 / 1 |
| Active board AF | **60 mm** | 56 mm |
| Housing AF | **64 mm** | 60 mm |
| 16-node ring diameter | **328.05 mm** | 307.55 mm |
| Active board | 4-layer, 1.6 mm; JLC04161H-7628-class stack | same |
| 2.4 GHz driven element | 42 mm outer / 22 mm inner hex ring, 1,108.5 mm² copper | same |
| 5.8 GHz patch | 13 mm hex, centred on the active target face | same |
| Patch-to-ring flat gap | 4.5 mm | same |
| Suspended carrier | **0.8 mm FR4, 2-layer, hex annulus 60 mm outer / 22 mm central hole** | 56 mm outer / 22 mm hole |
| Carrier height above active target face | **5.0 mm air** | same |
| TX / RX | 3-turn / 5-turn hex coils on opposite carrier faces | same turn counts |
| Switches | two **BGS12WN6** SPDT, one per band | same |
| Calibration | **no CAL throw**; separate provision required | same |
| MCU / memory | **ESP32-C5HR8-V1.2, 8 MB PSRAM in-package, 16 MB external QIO flash** | A12 compact: C5HF4, 4 MB flash, no PSRAM |
| Magnetometer | MMC5983MA | same |

The active stack is the existing inverted four-layer radio arrangement:

```
F.Cu    C5, two SPDT switches, clock, LDO, H-bridge, magnetometer, passives (outward)
        prepreg 0.2104 mm
In1.Cu  solid target ground (the ring's image plane is B.Cu, not In1)
        core 1.065 mm
In2.Cu  routing/power, clear under the 5.8 GHz patch
        prepreg 0.2104 mm
B.Cu    5.8 GHz driven patch in the central region; solid ground outside its clearance
        5.0 mm air
        0.8 mm suspended carrier, 22 mm central aperture
        ring/TX on the target-facing face; RX on the rear face
        2.4 GHz ring carrier / lofted coils
```

The 5.8 GHz patch is **1.2906 mm above In1**, as in A12. Its feed and coplanar clearance are not designed here. `B.Cu` must be ground outside the patch clearance so the air ring sees its image plane at the active target face; that ground should be cleared under the rim coils to avoid avoidable eddy-current loading. This is a recommendation, not a solved ground layout.

The **0.8 mm carrier is not optional** for this specification: without it there is no broadside 2.4 GHz ring at this aperture. The user's "optional passive stacked antenna PCB" can be the **second** parasitic ring (and/or a small 5.8 GHz parasitic patch) described in §4.

### C5HR8 + external QIO flash

The selected A16 MCU is **C5HR8-V1.2**: the high-temperature QFN48 part with **8 MB in-package PSRAM** and no in-package flash. It therefore needs an external 3.3 V QIO flash. The [C5 datasheet v1.5](https://documentation.espressif.com/esp32-c5_datasheet_en.pdf) allows up to **32 MB** of external flash. Options, with the A16 60/64 16-node planning cost:

| C5HR8 external flash | Flash part | In-package PSRAM | 60/64 ring planning cost | Increment vs HF4 baseline |
|---:|---|---:|---:|---:|
| 8 MB | GD25Q64ESIG | 8 MB | $141.75–156.89 | +$11.17–12.24 |
| **16 MB (selected)** | **GD25Q128ESIG** | **8 MB** | **$148.07–164.06** | **+$17.49–19.41** |
| 32 MB | W25Q256JVFIQ | 8 MB | $181.48–199.76 | +$50.90–55.11 |

Prices are LCSC listing snapshots for planning: [C5HR8](https://www.lcsc.com/product-detail/C54951940.html) $2.958 at 10+ / $2.6508 at 30+, [C5HF4](https://www.lcsc.com/product-detail/C54951939.html) $3.3629 / $3.0236, [GD25Q128ESIG](https://www.lcsc.com/product-detail/C2758105.html) $1.5178 / $1.3659 and [W25Q256JVFIQ](https://www.lcsc.com/product-detail/C779876.html) $3.7491 / $3.4536; add $0.10/node for flash decoupling. They exclude the RF/matching, calibration and optional-stack items listed in §7. The flash addon is cheap per node but not negligible: 16 MB adds about **$1.09–1.21 per node** net of the cheaper HR8 and support passives. The 32 MB option is the maximum supported but costs roughly three times the 16 MB increment for headroom this acquisition does not need.

The HR8 trade against HF4 is:

- **+8 MB PSRAM** and an external flash of 8/16/32 MB instead of 4 MB fixed in-package flash.
- **One fewer usable GPIO** under the default memory allocation: HR8/NF8R2LA expose 21, HF4 exposes 22. HR8 also changes the footprint from LGA48 to QFN48 with a centre ground pad. Both are −40…105 °C.
- The PSRAM is **Quad SPI, 80 MHz**, and is not a replacement for the flash or for high-speed 80 MS/s streaming. It is useful for decimated raw-IQ bursts, on-node processing, larger protocol stacks and 16 MB class firmware/OTA; it is not required for the current CSI/stepped-tone acquisition.

The [27 December RingLab update](A17-ringlab-iq-software-backlog.md) reports that upstream ESP-SDR has captured C5 receive raw I/Q at up to 80 MS/s through an undocumented engine. That makes the HR8's extra memory more relevant to a raw-I/Q bench branch, but it does not prove continuous PSRAM capture, phase continuity or coherent transmit. The selected MCU, geometry and sequential acquisition plan are unchanged.

The HF4 remains the minimum-cost option. A16 deliberately takes the HR8 +16 MB option for memory headroom; the board/pin map must be regenerated for QFN48, the external flash and the one-GPIO reduction.

### Selected CAD renders

These are concept-envelope renders of the selected 60/64 files, not fabrication drawings and not EM results.

![Selected A16 16-node 60/64 desktop ring](../../renders/sawaiz_c5_60_desktop_ring.png)

![Selected A16 target-facing carrier](../../renders/sawaiz_c5_60_module_front.png)

The target-facing carrier view has the front housing removed. The 42/22 mm ring and 3-turn TX are on the carrier front; the 13 mm 5.8 GHz patch is seen through the 22 mm aperture.

![Selected A16 carrier rear with five-turn RX](../../renders/sawaiz_c5_60_carrier_rear.png)

Carrier rear from the active-board side: five-turn 0.8 mm RX, 22 mm aperture and two ring feed posts.

![Selected A16 radio/outward face](../../renders/sawaiz_c5_60_module_rear.png)

Outward face: C5HR8, external 16 MB QIO flash, two BGS12WN6 SPDTs, MMC5983MA, H-bridge, USB-C and PETG housing.

## 3. 2.4 GHz ring: mode, suspension and validation

### 3.1 Mode identity

The scalar annular-ring eigenproblem, calibrated the same way as the 31.1 mm solid-patch reference (2.479 GHz), gives:

| Pair | n | Scaled frequency | H/V feed rank at 90° |
|---|---:|---:|---:|
| Lowest | 1 | **1.310 / 1.317 GHz** | rank 2, condition 1.01 |
| Next | 2 | **2.592 / 2.601 GHz** | effective rank 1, condition 105 |
| Next | 3 | 3.645 / 4.067 GHz | not relevant |

The n=1 pair is the degenerate **broadside dual-linear** pair. The n=2 pair has four azimuthal lobes and a broadside null. A 90° H/V feed pair samples only one n=2 combination (45° feeds would be needed for the two n=2 basis states, and the pattern would still not be broadside). For n=1, H at `(16,0)` and V at `(0,16)` are equivalent 90° feeds and are orthogonal by the six-fold symmetry.

### 3.2 The air gap is the mode enabler

For the same 42/22 metal pattern, the n=1 pair must move from 1.31 to 2.44 GHz—a factor 1.863. That needs an effective permittivity of only **1.239** (versus 4.3 for FR4). A 0.8 mm FR4 carrier separated from ground by 5 mm of air gives a quasi-static effective permittivity of **1.204**; the corresponding n=1 estimate is **2.476 GHz**. The quasi-static model is a 2-D finite-difference strip capacitance calculation including fringing, not a full-wave solver.

The openEMS model is a 42/22 ring on a 0.8 mm FR4 slab at z=5 mm over a PEC ground, with a 50 Ω lumped probe at the PDF H feed `(16,0)`:

| Run | FR4 | Air gap | Quasi-static prediction | openEMS parallel resonance | Fitted Q | Fitted R |
|---|---:|---:|---:|---:|---:|---:|
| Calibration | 1.6 mm | 5.0 mm | 2.345 GHz | **2.309 GHz** | 33.74 | 818 Ω |
| Selected | **0.8 mm** | **5.0 mm** | 2.476 GHz | **2.461 GHz** | **32.18** | **882 Ω** |

The openEMS resonance is the high-impedance parallel pole fitted from the extracted input impedance; S11 minima are not resonance frequencies for an unmatched 50 Ω probe. The 0.8 mm / 5 mm prediction is within 0.6 % of openEMS. The openEMS validation had the PDF V probe at `(0,18.5)` and measured **−52.6 dB** H-to-V coupling at 2.44 GHz. The symmetric `(0,16)` V feed is recommended; by the C6 symmetry it has the same H response and is not yet separately run.

The validation is strictly a ring check:

- no 5 GHz patch, coils, SPDT, C5, matching, housing or feed transition;
- the FR4 slab was modelled full, not with a 22 mm central dielectric cutout; the copper was the correct annulus;
- in-plane mesh 1 mm; the result is an unmatched probe check, not a gain/pattern result.

Those limits matter, but they settle the question that blocked the PDF: a 42/22 hexagonal ring **can** be an n=1 dual-linear radiator in the 2.4 GHz band once it is air-suspended; it cannot be one on directly grounded FR4.

![Raw openEMS suspended-ring S11, input resistance/reactance, fit and H-to-V coupling](../../renders/openems_ring_validation.png)

*Raw openEMS ring validation.* The H-port is unmatched, so S11 is not expected to be below −10 dB. The n=1 evidence is the high-Z parallel pole in the extracted input impedance (2.461 GHz, Q≈32.2 for the selected 0.8 mm carrier; 2.309 GHz, Q≈33.7 for the 1.6 mm calibration carrier), not an S11 minimum. H-to-V coupling is −52.6 dB at 2.44 GHz. The plots use the PDF V probe at (0,18.5); the recommended symmetric V feed is (0,16).

### 3.3 Single ring and the optional 80 MHz stack

With the fitted Q = 32.18, an ideally matched single element has a −10 dB band of **2.415–2.465 GHz (50 MHz)**. That is adequate for narrowband/one WiFi channel, not the full 80 MHz tomography band.

An ideal lossless two-pole estimate using the project's coupled-resonator model needs both isolated rings at about **2.474 GHz** with coupling **C_c = 1.214 pF**. The resulting worst in-band S11 is **−10.40 dB**, with full coverage of 2.400–2.480 GHz. For two identical 42/22 rings the parallel-plate coupling estimate gives an axial separation of **about 8.1 mm**. That is a large additional stack and must be verified with the real fringing/field distribution. A narrower/patterned parasitic ring can reduce the required spacing, but it becomes a different coupled-resonator design and is not claimed here.

The validated driven ring is at 2.461 GHz, already near the 2.474 GHz stacked target (0.5 % low). Trim the gap/outer or final carrier geometry to the chosen target before freezing both rings. A second ring is optional for the base design, but **required for 80 MHz at −10 dB**.

## 4. 5.8 GHz patch and the second stack

On the existing 1.2906 mm FR4 stack, the hex-patch model gives:

| Width AF | Scalar resonance |
|---:|---:|
| 13.0 mm | **5.79 GHz** |
| 13.7 mm | 5.50 GHz |
| 14.0 mm | 5.39 GHz |

**13 mm is the 5.8 GHz choice.** It sits inside the ring's 22 mm aperture with 4.5 mm clearance. A 14 mm patch would be a lower-5 GHz design, not a 5.8 GHz replacement. The C5's whole 5.18–5.885 GHz range cannot be covered by this one patch; the design keeps the A12 5.725–5.875 GHz 5.8 GHz plan.

The openEMS 13 mm isolated-patch check had no ring, a full ground plane and a 50 Ω probe at `(3,0)`. Mesh refinement moved the apparent loaded parallel pole from **5.137 GHz at 1 mm** to **5.514 GHz at 0.5 mm**, and the fitted Q is about **27.6**. The vector is still moving toward the scalar 5.79 GHz; it is not mesh-converged and the 50 Ω probe is unmatched, so the scalar value is retained for sizing. With Q≈27.6 the ideally matched single patch covers about **5.731–5.870 GHz (139 MHz)**, nearly the 150 MHz 5.8 GHz band. For full coverage with margin, the two-pole estimate needs a second patch at **C_c = 0.438 pF**, an axial separation of **about 3.0 mm**, with worst S11 about **−12.3 dB**.

![Raw openEMS 13 mm 5.8 GHz patch S11, impedance and mesh convergence](../../renders/openems_patch_mesh.png)

*Raw openEMS 5.8 GHz patch check.* The 13 mm patch alone, full ground, 1.2906 mm FR4, 50 Ω probe at (3,0); no ring or matching. The apparent parallel pole moves from 5.137 GHz at a 1 mm in-plane mesh to 5.514 GHz at 0.5 mm. The 50 Ω probe loads the patch and the mesh is not converged; the 13 mm width is retained from the scalar model, so this is a feed/mesh check rather than a final 5.8 GHz validation. The S11 minima are not used as resonance.

The two stack spacings are different: the 2.4 GHz parasitic ring wants about 8 mm, the 5.8 GHz parasitic patch about 3 mm. They cannot be assumed to share one planar spacer board. A stepped or separate carrier is a design task, and the 5.8 GHz parasitic patch would sit inside the ring hole. If the optional stack is omitted, use the single-ring/20 MHz-channel case for 2.4 GHz and accept the 5.8 GHz band-edge margin.

## 5. Magnetic coil design

### 5.1 Across-flats convention and corrected layout

An across-flats (AF) dimension is **twice** the radial coordinate. For a copper trace of radial width `w`, the centreline pitch for a `w` trace and edge gap `g` is `w + g` radially, hence `2 × (w + g)` in AF units. The copper boundaries are `centreline ± w` AF. This is the convention used by the PDF vector and by the corrected A13 and A16 calculations.

- A12 baseline: TX 3 turns at 53.6/52.4/51.2 mm AF; RX five turns at 47.6/46.4/45.2/44.0/42.8 mm plus a 49.4 mm one-turn; **0.4 mm radial traces**, 0.2 mm gaps; coils about 7.67 mm in front of the target face.
- Selected A16: TX 3 turns at **58.0/56.92/55.84 mm AF**, 0.38 mm trace / 0.16 mm gap; outer copper edge 58.38 mm (0.81 mm to the 60 mm board edge), inner edge **55.46 mm**. RX five turns at **54.26/52.26/50.26/48.26/46.26 mm AF**, **0.8 mm trace** / 0.2 mm gap; outer edge 55.06 mm and inner edge **45.46 mm**.
- TX and RX have a projected **0.4 mm AF (0.2 mm radial) gap**, so they no longer overlap in projection. The ring-to-RX gap is **3.46 mm AF (1.73 mm radial)**, leaving a 1.73 mm annular strip on the carrier.
- TX sits on the target-facing face at 5.8 mm from the active target face; RX is on the rear face at 5.0 mm, across the 0.8 mm carrier.

| Metric | A12 (5+1) | A16 60/64 (5-turn, 0.8 mm) | Change |
|---|---:|---:|---:|
| TX field at target per amp | 4.341×10⁻¹⁰ T/A | 4.031×10⁻¹⁰ T/A | −7.1 % |
| RX five-turn area sum | 0.0109725 m² | 0.0109728 m² | **+0.003 %** |
| TX DC resistance | 0.669 Ω | 0.765 Ω | +14.3 % |
| RX DC resistance | 1.172 Ω | **0.535 Ω** | **−54.4 %** |
| Coil-noise FOM, B_TX·M_RX/√R_RX | 4.400×10⁻¹² | **6.049×10⁻¹²** | **+37.5 %** |
| Power-limited round-trip FOM | 5.379×10⁻¹² | **6.916×10⁻¹²** | **+28.6 %** |
| Preamp-noise-limited B_TX·M_RX | 1.000 | 0.929 | **−7.1 %** |

The 60 mm unit is the useful choice because it is the one that fits the **0.8 mm** wide RX while retaining the non-overlapping five-turn TX/RX layout and ring clearance. At 56 mm, the same 0.8 mm RX would put its inner edge at 41.66 mm AF, inside the 42 mm ring; it does not fit. The compact 56/60 fallback therefore uses a **0.4 mm RX**: FOM 0.965×, power FOM 0.936× and raw product 0.904× the A12 baseline. The 60/64 option is better than that compact option in every magnetic figure (+42 % FOM, +2.7 % raw product). The scalar PSF stays **33.1 mm at 2.4 GHz and 13.9 mm at 5.8 GHz**.

The A16 five-turn-only receiver matches the old five-plus-one area sum at 60/64; against the old five-turn loop alone it is **+23.8 %**. The raw-product 7 % loss versus the A12 total comes from removing the old one-turn and from the larger ring radius. If measured preamplifier noise dominates, the 0.8 mm choice is not the raw-signal maximum; use a narrower RX (below). The 0.8 mm choice is the coil-noise-limited SNR case.

### 5.2 RX trace-width trade

The same 60/64 TX and turn count, changing only RX trace width:

| RX trace | RX moment | RX R (DC) | Coil-noise FOM vs A12 | Raw B_TX·M_RX vs A12 |
|---:|---:|---:|---:|---:|
| 0.18 mm (PDF) | 0.012334 m² | **2.523 Ω** | **0.711×** | 1.044× |
| 0.30 mm | 0.012062 m² | 1.497 Ω | 0.903× | 1.021× |
| 0.40 mm | 0.011839 m² | 1.112 Ω | 1.029× | 1.002× |
| **0.80 mm (selected)** | 0.010973 m² | **0.535 Ω** | **1.375×** | 0.929× |

The PDF's 0.18 mm RX has 12.4 % more turn area than 0.8 mm and 4.7× its resistance. Its coil-noise FOM is the worst of the four, but its raw induced signal is the highest. With a typical 1 nV/√Hz preamplifier, the coil's thermal noise is only about 0.2 nV/√Hz, so the 0.18 mm option is slightly better in total signal; with a low-noise preamp below roughly 0.2 nV/√Hz, the 0.8 mm trace wins on SNR. The 0.4 mm row is the robust compromise: raw signal essentially equal to A12 with slightly better coil-noise FOM. **The trace width cannot be frozen until the receive preamplifier noise is measured.** The CAD concept shows the 0.8 mm variant because it is the stated coil-noise objective and it is the layout that needs the 60 mm rim.

TX is kept at 0.38 mm for target field under the planned current-limited drive; its DC resistance is under 0.8 Ω. Direct TX/RX mutual coupling, the 0.8 mm carrier separation and ground-plane eddy currents are **not** calculated; they are now the main magnetic gates.

## 6. Feed, matching and calibration

- **2.4 GHz ring feeds:** H `(16,0)`, V `(0,16)`, two 90° probes at the same radius. The openEMS run used the PDF V radius 18.5 mm; the symmetric 16 mm V feed is the intended design. The ring input resistance at resonance is high (about 880 Ω), so a low-Q L-network or a repositioned probe is required. The matched band will not be the unmatched-probe S11. No matching network or via transition is designed here.
- **5.8 GHz patch feeds:** H `(3,0)`, V `(0,3)` or the equivalent ±45° pair at 3.3 mm; two orthogonal probes, sequential selection. The openEMS 50 Ω probe is poorly matched at the raw patch, so its S11 minima are not the design match. The 5.8 GHz feed must pass from F.Cu through/around the active stack to B.Cu.
- **SPDT:** both parts are BGS12WN6 (0.05–9 GHz, 26 dBm). Each uses its two throws for the two polarisations. There is **no CAL throw**; adding a separate calibration antenna/coupler or a third switch is outside the user's two-switch specification and must be resolved. C5 is 1T1R, so bands and polarisations are sequential and the two SPDT control lines can be shared only if timing/port isolation is verified.
- **ngspice:** not used. The feed networks are first-order matching problems whose values depend on the unmodelled 5 mm feed pin and PCB stack. A closed-form L-network is feasible; ngspice would be appropriate only after extracting a de-embedded S1P for the final feed transition. No ngspice is installed on Chimera, and installing it would not resolve the missing transition model.

## 7. Cost planning

Keeping the **required** separate antenna/coil carrier (the A13 table dropped it), growing the main board and housing, and substituting two BGS12WN6 SPDTs for two $0.30 SP3Ts:

| Option | 16-node ring planning range |
|---|---:|
| Previous A12, 56/60, two SP3T | $130.59–$136.01 |
| Compact A16, 56/60, two SPDT, HF4 | **$127.07–$141.13** |
| A16 60/64, two SPDT, HF4 reference (no PSRAM) | **$130.58–$144.65** |
| **Selected A16 60/64, C5HR8 + 16 MB flash** | **$148.07–$164.06** |

Assumptions: existing A12 BOM; LCSC snapshot C5HF4 $3.3629 at 10+ / $3.0236 at 30+, C5HR8 $2.958 / $2.6508, GD25Q128ESIG 16 MB $1.5178 / $1.3659 and $0.10/node flash support; 1.30 $/board area, 0.20 $/housing area, BGS12WN6 $0.19–$0.46 each, 0.8 mm annular carrier treated as cost-neutral against the old passive board. The 8 MB and 32 MB HR8 options are in §2. Excluded: optional second ring/parasitic patch, separate calibration provision, feed/matching parts, hubs, cables, shipping, taxes, labour, assembly. It is planning arithmetic, not a JLC quote.

## 8. What is established and what is not

**Established by the equations/numerical checks**

- The 42/22 ring's usable broadside pair is n=1; the PDF n=2 pair is not broadside.
- A 0.8 mm FR4 carrier with a 5 mm air gap moves n=1 into the 2.4 GHz band; openEMS finds 2.461 GHz and Q≈32.2.
- The symmetric H/V feed pair gives two orthogonal n=1 states; the validation H probe sees −52.6 dB to the V probe at 2.44 GHz.
- The single ring is about a 50 MHz matched band; a correctly coupled second ring reaches the 80 MHz band in the ideal model.
- The 5.8 GHz 13 mm patch is the 5.8 GHz choice; 14 mm is the lower-5 GHz design.
- The 60/64 cell is the one that fits the 0.8 mm RX; the 56/60 cell can only use a narrower RX. The 60/64 cell is better than that compact option in coil-noise FOM and raw magnetic product.
- The PDF's 0.18 mm RX has the highest raw induced signal but the worst coil-noise FOM. The trace-width choice cannot be frozen until the receive preamp noise is measured.

**Not established**

- No combined 2.4/5.8 GHz antenna model; the ring, carrier, aperture and 5 GHz patch have not been simulated together.
- No gain, efficiency, pattern, front-to-back or cross-polar isolation result.
- No feed transition, matching network, SPDT/C5 loading, coil copper or housing in the EM model.
- No TX/RX mutual coupling, ground eddy-current, magnetometer self-field or noise measurement.
- No calibration provision with the two-SPDT architecture.
- The optional second ring and 5.8 GHz parasitic patch are first-order stacks, not validated.

## 9. Next gates

1. **60/64 is selected.** The concept CAD and renders now use that envelope; 56/60 remains the compact historical fallback. Both need the 0.8 mm suspended 42/22 ring carrier.
2. **Choose single-ring or 80 MHz stacked.** The required carrier gets the correct mode; the optional ~8.1 mm second ring is what covers 2.4 GHz 2.400–2.480 GHz at −10 dB. Decide before the next mechanical revision because housing depth changes.
3. **Measure the receive preamp noise** and choose the RX trace width. The 0.8 mm design is the coil-noise-limited case; 0.4 mm is the raw-signal/coil-noise compromise, and 0.18–0.3 mm is preferable only if amplifier noise clearly dominates coil thermal noise.
4. **Design the two ring feed transitions** across the 5 mm air gap and the 5.8 GHz feed through the active stack, then extract the de-embedded impedances. Match the symmetric H/V pair; do not tune to the raw openEMS S11 minima.
5. **Validate the combined tile** with the 5.8 GHz patch, 22 mm carrier aperture, both rings, coils terminated and switches/C5 representative. Measure pattern, efficiency, H/V isolation, TX/RX coupling and magnetometer self-field.
6. **Resolve calibration without a switch CAL throw**, and confirm the C5 SPDT timing/port-isolation plan.

The selected 60/64 CAD is a concept envelope, not a fabrication release. A12 is retained as the 56/60 historical baseline. The unresolved gates above must close before layout or a build.
