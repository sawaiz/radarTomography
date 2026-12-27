# A16 — Ideal C5 unit cell: air-suspended 2.4 GHz ring, concentric 5.8 GHz patch and rim coils

**Decision:** the signal-first geometry is **60 mm across-flats board / 64 mm housing**, **16 nodes**, ESP32-C5 only, with the 2.4 GHz ring on a **required 0.8 mm suspended passive carrier** and the 5.8 GHz patch driven on the active board inside the ring aperture. The compact fallback is **56 mm board / 60 mm housing**; it fits the same apertures but gives less magnetic signal. Both use the current housing rule of a 2 mm radial wall.

**Status:** equation-first design study with **one openEMS validation of the suspended ring**. There is no combined dual-band full-wave model, gain/pattern result, feed matching/transition design, TX/RX mutual-coupling solve or bench data. This note recommends the geometry for the next CAD revision; the selected CAD and README baseline remain [A12](A12-c5-desktop.md) until that revision is made. The supplied [60 mm PDF](SAWAIZ_60mm.pdf) is **not** adoptable as drawn.

![Equation-first C5 unit: plan, exploded stack and ideal matched bandwidths](../../renders/sawaiz_A16_ideal_stack.png)

Files: [design summary](../../results/sawaiz_ideal_design/summary.json) · [openEMS validation data](../../results/sawaiz_ideal_design/openems_validation.json) · [raw processed openEMS curves](../../results/sawaiz_ideal_design/openems_curves.npz) · [openEMS simulation script](../../em/hex60/antenna_sim.py) · [figure generator](../../openems_validation_figures.py) · [design script](../../sawaiz_ideal_design.py) · [source PDF](SAWAIZ_60mm.pdf).

## 1. What the PDF got wrong and what it got right

The reference PDF is a useful antenna/coil cartoon, but three things do not survive a modal/vector check:

1. **The 42/22 ring on grounded FR4 is not a 2.4 GHz broadside antenna.** Its lowest pair is n=1 at **1.31/1.32 GHz**; the intended 2.59/2.60 GHz pair is **n=2**, whose on-axis radiation integral vanishes. The n=2 pair is not made broadside by feeding it. At 90° H/V feeds it is also effectively rank one. Do not scale the outer diameter to 46 mm and call that a 2.44 GHz broadside solution.
2. **The PDF's turn pitch is trace+gap, not twice trace+gap.** The vector PDF has TX/RX pitches 0.54/0.32 mm. The TX and RX therefore have a **0.64 mm radial gap**, not an overlap. The earlier A13 convention doubled the pitches and halved the copper width; A13 has been corrected.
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
| MCU / magnetometer | ESP32-C5HF4 / MMC5983MA | same |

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

### 5.1 Correct baseline and the 60 mm choice

The A12 CAD coil bands are **0.4 mm** wide, not 0.8 mm. The PDF's thin RX (0.18 mm) maximises turn area, but its DC resistance is much higher. Using 1 oz copper, exact hexagonal-loop axial fields and the actual carrier offsets:

- A12 baseline: TX 3 turns at 53.6/52.4/51.2 mm centerline; RX five turns at 47.6/46.4/45.2/44.0/42.8 mm plus a 49.4 mm one-turn; **0.4 mm traces**; coil plane about 7.67 mm in front of the active target face.
- Signal-first design: TX 3 turns at **58.19/57.65/57.11 mm AF**, 0.38 mm trace / 0.16 mm gap; RX five turns at **56.32/55.32/54.32/53.32/52.32 mm AF**, **0.8 mm trace** / 0.2 mm gap; TX at 5.8 mm and RX at 5.0 mm in front of the active target face; ring-to-RX gap **9.92 mm AF**.

| Metric | A12 baseline | 60/64 design | Change |
|---|---:|---:|---:|
| TX field at target per amp | 4.341×10⁻¹⁰ T/A | 4.129×10⁻¹⁰ T/A | −4.9 % |
| RX five-turn area sum | 0.0109725 m² | **0.0127854 m²** | **+16.5 %** |
| TX DC resistance | 0.669 Ω | 0.775 Ω | +16 % |
| RX DC resistance | 1.172 Ω | **0.578 Ω** | **−51 %** |
| Coil-noise FOM, B_TX·M_RX/√R_RX | 4.400×10⁻¹² | **6.945×10⁻¹²** | **+57.8 %** |
| Power-limited round-trip FOM | 5.379×10⁻¹² | **7.890×10⁻¹²** | **+46.7 %** |
| Preamp-noise-limited B_TX·M_RX | 1.000 | **1.108** | **+10.8 %** |

The 60 mm unit wins even though each module is farther from the centre: the larger RX aperture more than compensates. The 56 mm compact design gives **+49.1 % coil-noise FOM** and **+43.6 % power FOM**, with the preamp-limited product essentially unchanged (+0.8 %). It is the right choice only if the 60 mm housing cannot be accommodated. The scalar 16-node PSF is essentially unchanged: **33.1 mm at 2.4 GHz and 13.9 mm at 5.8 GHz** for both 60 and 64 mm pitches. A larger module/housing keeps improving the magnetic product in this model; there is no finite physics-only optimum. The 60 mm version is the signal-first engineering choice, not a claim that 64/68 mm would be worse magnetically.

### 5.2 Why the PDF's 0.18 mm RX is not adopted

At the 60/64 size, the RX trace-width trade is:

| RX trace | RX moment | RX R (DC) | Coil-noise FOM vs A12 | Preamp-limited signal vs A12 |
|---:|---:|---:|---:|---:|
| 0.18 mm (PDF) | 0.013518 m² | **2.642 Ω** | **0.78×** | 1.17× |
| 0.30 mm | 0.013374 m² | 1.577 Ω | 1.00× | 1.16× |
| 0.40 mm (A12) | 0.013255 m² | 1.177 Ω | 1.15× | 1.15× |
| **0.80 mm (selected)** | 0.012785 m² | **0.578 Ω** | **1.58×** | **1.11×** |

The PDF's 0.18 mm RX gains about 6 % more induced signal than 0.8 mm but has 4.6× the resistance; if the coil's thermal noise matters, its SNR FOM is about half. The 0.8 mm trace keeps within about 4 % of the turn area while nearly halving the A12 resistance. If a low-noise preamp dominates the receive noise, the 0.18 mm maximum-area variant can recover a few percent of signal; that needs the preamp's voltage-noise measurement before freezing the width. TX is kept at 0.38 mm for target field under the planned current-limited drive; its DC resistance is still under 0.8 Ω.

The RX is five turns only; the old one-turn loop is removed. At 60/64 the five-turn area exceeds the old five-plus-one sum by **16.5 %**; at 56/60 it matches it. The net signal figures above include that removal. Direct TX/RX mutual coupling, the carrier's 0.8 mm separation and ground-plane eddy currents are **not** calculated; they are now the main magnetic gates.

## 6. Feed, matching and calibration

- **2.4 GHz ring feeds:** H `(16,0)`, V `(0,16)`, two 90° probes at the same radius. The openEMS run used the PDF V radius 18.5 mm; the symmetric 16 mm V feed is the intended design. The ring input resistance at resonance is high (about 880 Ω), so a low-Q L-network or a repositioned probe is required. The matched band will not be the unmatched-probe S11. No matching network or via transition is designed here.
- **5.8 GHz patch feeds:** H `(3,0)`, V `(0,3)` or the equivalent ±45° pair at 3.3 mm; two orthogonal probes, sequential selection. The openEMS 50 Ω probe is poorly matched at the raw patch, so its S11 minima are not the design match. The 5.8 GHz feed must pass from F.Cu through/around the active stack to B.Cu.
- **SPDT:** both parts are BGS12WN6 (0.05–9 GHz, 26 dBm). Each uses its two throws for the two polarisations. There is **no CAL throw**; adding a separate calibration antenna/coupler or a third switch is outside the user's two-switch specification and must be resolved. C5 is 1T1R, so bands and polarisations are sequential and the two SPDT control lines can be shared only if timing/port isolation is verified.
- **ngspice:** not used. The feed networks are first-order matching problems whose values depend on the unmodelled 5 mm feed pin and PCB stack. A closed-form L-network is feasible; ngspice would be appropriate only after extracting a de-embedded S1P for the final feed transition. No ngspice is installed on Chimera, and installing it would not resolve the missing transition model.

## 7. Cost planning

Keeping the **required** separate antenna/coil carrier (the A13 table dropped it), growing the main board and housing, and substituting two BGS12WN6 SPDTs for two $0.30 SP3Ts:

| Option | 16-node ring planning range |
|---|---:|
| Current A12, 56/60 | $130.59–$136.01 |
| Compact A16, 56/60, two SPDT | **$127.07–$141.13** |
| Signal-first A16, 60/64, two SPDT | **$130.58–$144.65** |

Assumptions: existing A12 BOM, C5 price tiers, 1.30 $/board area, 0.20 $/housing area, BGS12WN6 $0.19–$0.46 each, 0.8 mm annular carrier treated as cost-neutral against the old passive board. Excluded: optional second ring/parasitic patch, separate calibration provision, feed/matching parts, hubs, cables, shipping, taxes, labour, assembly. It is planning arithmetic, not a JLC quote.

## 8. What is established and what is not

**Established by the equations/numerical checks**

- The 42/22 ring's usable broadside pair is n=1; the PDF n=2 pair is not broadside.
- A 0.8 mm FR4 carrier with a 5 mm air gap moves n=1 into the 2.4 GHz band; openEMS finds 2.461 GHz and Q≈32.2.
- The symmetric H/V feed pair gives two orthogonal n=1 states; the validation H probe sees −52.6 dB to the V probe at 2.44 GHz.
- The single ring is about a 50 MHz matched band; a correctly coupled second ring reaches the 80 MHz band in the ideal model.
- The 5.8 GHz 13 mm patch is the 5.8 GHz choice; 14 mm is the lower-5 GHz design.
- With equal wide RX traces, the 60 mm module has a modest magnetic advantage over 56 mm despite the larger ring radius.
- The PDF's 0.18 mm RX trace is not an SNR-optimal choice once coil resistance is included.

**Not established**

- No combined 2.4/5.8 GHz antenna model; the ring, carrier, aperture and 5 GHz patch have not been simulated together.
- No gain, efficiency, pattern, front-to-back or cross-polar isolation result.
- No feed transition, matching network, SPDT/C5 loading, coil copper or housing in the EM model.
- No TX/RX mutual coupling, ground eddy-current, magnetometer self-field or noise measurement.
- No calibration provision with the two-SPDT architecture.
- The optional second ring and 5.8 GHz parasitic patch are first-order stacks, not validated.

## 9. Next gates

1. **Freeze the stack choice.** If the 60 mm module is acceptable, adopt 60/64; otherwise use 56/60. Both need the 0.8 mm suspended 42/22 ring carrier.
2. **Choose single-ring or 80 MHz stacked.** The required carrier gets the correct mode; the optional ~8.1 mm second ring is what covers 2.4 GHz 2.400–2.480 GHz at −10 dB. Decide before CAD because the housing depth changes.
3. **Measure the receive preamp noise** and choose the RX trace width. The 0.8 mm design is the robust starting point; 0.18–0.3 mm is only preferable if amplifier noise clearly dominates coil thermal noise.
4. **Design the two ring feed transitions** across the 5 mm air gap and the 5.8 GHz feed through the active stack, then extract the de-embedded impedances. Match the symmetric H/V pair; do not tune to the raw openEMS S11 minima.
5. **Validate the combined tile** with the 5.8 GHz patch, 22 mm carrier aperture, both rings, coils terminated and switches/C5 representative. Measure pattern, efficiency, H/V isolation, TX/RX coupling and magnetometer self-field.
6. **Resolve calibration without a switch CAL throw**, and confirm the C5 SPDT timing/port-isolation plan.

The current selected CAD remains A12 until gates 1–4 are accepted; this note is the analytical basis for that next revision, not a fabrication release.
