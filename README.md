# RingLab · microwave tomography

**How much detail can a ring of inexpensive radios recover?** RingLab is a bench project for phase-coherent microwave tomography with low-cost 2.4 GHz ESP32 radios and modular antennas. The current physical baseline is **HEX-A1b**: 48 hexagonal modules around a ring, 23 staggered rows, **1,104 modules**, with the radio in the hex annulus and a two-feed switched patch.

> **Status:** A1b module/ring CAD, the 3D assembly and renders are complete; idealised array/antenna and synthetic Born tomography models exist. **No HEX full-wave solve or fabricated HEX hardware exists yet**, the active PCB is not orderable, and the ring hub (power, data and phase reference) is not designed. The 28.7 mm square P2 antenna remains the last full-wave-validated antenna and is the calibration anchor for future work.

[Navigation: A0](docs/hex64/A0.md) · [A1](docs/hex64/A1.md) · [A1b CAD/renders](docs/hex64/A1b-cad-renders.md) · [A2 coherence](docs/hex64/A2-coherent.md) · [A3 power/sensors](docs/hex64/A3-power-acoustic.md) · [A4 USB-C](docs/hex64/A4-usb-c.md) · [A5 synthetic test](docs/hex64/A5-synthetic-testpattern.md) · [A6 torso test](docs/hex64/A6-body-slice.md) · [A7 frequency sweep](docs/hex64/A7-frequency-sweep.md) · [A8 timing/motion](docs/hex64/A8-timing-motion.md) · [A9 sweep + multi-TX](docs/hex64/A9-frequency-sweep-multitx.md) · [Renders](#renders) · [CAD and DRC](#cad-and-drc-status) · [Results](#model-results) · [Synthetic test](#synthetic-test-pattern-and-reconstruction) · [Torso test](#torso-slice-with-tissue-dielectric-properties) · [Frequency sweep](#frequency-sweep-constraints) · [Multi-TX](#coherent-multi-tx-illumination) · [Timing and motion](#capture-timing-motion-and-superresolution) · [Reproduce](#reproduce-the-results)

## Status at a glance

| Area | Current decision or state |
|---|---|
| Module | Hexagonal 60 mm housing / 56 mm PCB, radio in the annulus, two orthogonal slant feeds at radius 8 mm |
| Stack | 4-layer JLC04161H-7628, flipped: radio on outward F.Cu, ground In1, annulus routing In2, driven patch on inward B.Cu |
| Switch | **BGS13SN8E6327 SP3T**, two patch throws plus CAL; replaces the SKY13418 SP8T |
| Radio | **ESP32-C3FH4** per node; ESP-SDR supports C3 |
| Clock | Local **40 MHz crystal** Y1 with load capacitors C40/C41 for normal USB-C operation; private clock/RF-pilot parts removed |
| USB-C | On the **rear face**, mating axis **tangent to the ring**, with a rear-housing cable cutout |
| Ring | **48 nodes × 23 rows = 1,104 nodes**, 915.4 mm module-centre ring diameter, 1.212 m housing envelope |
| CAD/3D | Full ring SolidCraft, one-module-plus-cable SolidCraft, four Blender renders made on Chimera |
| Active PCB | Draft: **19 DRC violations and 19 unconnected pads**; not orderable |
| Synthetic 2D test | 48-node layer, seeded density phantom, 182,736 ordered channels; Born + TV recovers 10.3 % NRMSE and 0.93 support IoU |
| Torso test | Anatomy-like torso with IT'IS/Gabriel εr/σ, eight paired empty/loaded captures; 8 captures cut nulled data error to 5.3 % and give 8.8 % 30 mm-block εr NRMSE |
| Frequency sweep test | 4 × HT20, 3 × HT40 and one 20 MHz channel recover A5 at ~10.3 % noiseless NRMSE; extra channels give small noise gain, not resolution. Ideal 81 × 1 MHz is not native |
| Multi-TX test | At 16 patterns, harmonic/random/focused simultaneous illumination gives 9.3–10.7 % vs 10.3 % for sequential 48-TX on A5; 8 low harmonics fail (20.1 %); needs separate RX aperture |
| Timing/motion | One global RX snapshot per TX packet, not a full-matrix global shutter; 48-node 4 × HT20 frame ≈0.4–1.9 s, 1,104-node ≈9–44 s (best case, one pol) |
| Hub | Not designed. Must distribute power, data and the shared phase reference/clock; a local crystal does not make the nodes coherent |

## HEX-A1b physical baseline

A1b replaces the earlier 52 mm housing / 48 mm PCB A1 target for the physical build. The existing Mag60D radio placement (ESP32-C3, crystal/clock, switch, passives, USB-C) needs the original 60 mm housing / 56 mm PCB to fit; the 52/48 variant is retained as a cost comparison. A1b therefore costs about one-third more PCB and housing area than A1: PCB area rises from 1,995 to 2,715 mm² (+36%) and housing area from 2,342 to 3,118 mm² (+33%).

| Parameter | HEX-A1b |
|---|---:|
| Housing / PCB across flats | 60 mm / 56 mm |
| PCB thickness | 1.6 mm |
| Driven / passive patch | 31.1 mm / 31.1 mm across flats |
| Driven-to-passive copper gap | 6.0 mm |
| Feed | Two orthogonal slant probes at ±45°, radius 8.0 mm |
| Nodes per ring / rows | 48 / 23 |
| Staggered row pitch | 51.9615 mm, alternating rows offset by half a pitch |
| Row-centre span | 1.143 m |
| Housing envelope height | 1.212 m |
| Ring diameter (module centres) | 915.4 mm |
| Total nodes | 1,104 |
| Scalar PSF, horizontal / vertical | 38.1 mm / 41.3 mm |
| First equal two-target split | 68 mm vertical / 64 mm horizontal |
| Active board size / outline | 56 mm hexagon across flats |

### Layer stack and RF architecture

The 4-layer stack is used **flipped** so the driven patch sits on the inward-facing side while the radio faces outward in the annulus:

- **F.Cu** — ESP32-C3, switch, matching network and passives in the annulus; USB-C on the rear/outward side.
- **In1** — solid ground.
- **In2** — local routing only in the annulus; kept clear under the driven patch.
- **B.Cu** — 31.1 mm driven hex patch facing the target; the passive patch is on a separate 56 mm passive board across the 6 mm air gap.

The patch-to-In1 separation is **1.2906 mm** in the nominal JLC04161H-7628 stack. This is a 1.6 mm four-layer build, not the six-layer JLC06161H-3313 stack that was also evaluated. Six layers would change the patch height and passive loading, and is not needed for the annulus routing. See [A1](docs/hex64/A1.md) for the stack comparison and [A0](docs/hex64/A0.md) for the blocking-layout finding that drove the annulus architecture.

The patch feed is a **BGS13SN8 SP3T** with two feed throws and one calibration throw. It is a polarization/feed selector, not a phase shifter: coherent phase and amplitude control must come from the ESP32 baseband plus a shared reference and per-channel calibration.

### Local 40 MHz crystal fallback

A1b adds the local-clock fallback for normal USB-C host/cable operation:

- **Y1** 3225 four-pin 40 MHz crystal at module-relative (23, −8).
- **C40 / C41** 0402 load capacitors at (19.8, −8) and (26.2, −8).
- XP/XN routed to U1 pads 30 and 29, with GND vias at the crystal/capacitor ground pads.
- The private reference components **U4, L21, L22, C21, C22, C14 and C15** and the CLK± / RF± / REF tracks were removed to free the area and avoid conflicting clock/RF paths.
- The calibration network (R11–R13/C16) is retained. The board's component values now read `40 MHz 3225` and `15pF C0G 0402`; confirm the chosen crystal's load capacitance and adjust C40/C41 before fabrication.

This fallback is **not** a coherence solution. A local crystal lets a module run normally from an ordinary USB-C host, but each crystal has its own phase and drift. The shared clock/reference, controlled-length distribution and calibration still have to come from the ring hub/backplane; see [A2](docs/hex64/A2-coherent.md). In the current A1b board the private external-reference interface is removed, so coherent operation is explicitly deferred.

### USB-C: data on normal USB, port tangent to the ring

USB-C carries **digital measurement/control data** on normal USB 2.0 D+/D− (ESP32-C3 native USB Serial/JTAG, full speed, 12 Mbit/s) and 5 V power, not the phase reference. Phase reference and clock are physical signals and need a shared distribution; they are not reconstructed from USB packets.

- **J1** is on the rear face, centred at relative z = −24 mm (KiCad y = −24 mm), rotated so its mating axis is **−X**: tangent to the ring rather than pointing out of a radial edge.
- The rear housing has a narrow cutout at x = −16.5 mm, z = −24 mm, approximately **6.5 × 8 × 10 mm**, so the plug and cable can enter from the side and be routed tangentially around the ring.
- Normal-USB-C fallback uses VBUS/GND, CC1/CC2 with 5.1 kΩ Rd resistors, and D+/D−. SBU/SuperSpeed lines are not relied on, so ordinary USB 2.0 cables/hosts work.
- The cable is modelled in [RingLab-HEX-A1b-detail.solidcraft](cad/RingLab-HEX-A1b-detail.solidcraft), the cutaway and the ring-sector renders. The full ring shows the USB-C receptacle on every module but not 1,104 separate cables.
- A1b models a USB-C receptacle **per module**. The earlier cost study recommends a hub/backplane link for production because 1,104 receptacles and cables add roughly $750–850 in connectors alone plus harness and assembly. That is an open architecture/cost decision, not yet resolved; see [A3](docs/hex64/A3-power-acoustic.md) and [A4](docs/hex64/A4-usb-c.md).

![HEX-A1b full ring: 48 nodes by 23 rows, with the rear/annulus view and a USB-C receptacle on every module](renders/hex_a1b_full_ring.png)

## Renders

All four renders were produced headlessly on **Chimera** with Blender 5.1.1, Cycles and **OptiX on an RTX 3070**, using [hex_a1b_renders.py](blender/hex_a1b_renders.py). They match the A1b SolidCraft dimensions. The full-ring scene omits the front/passive stack for tractability; the SolidCraft assembly contains all 9,936 bodies.

**Module cutaway** — a front quadrant is cut away to show the passive stack, 31.1 mm driven hex patch and the tangential USB-C plug/cable at the rear-left:

![HEX-A1b module cutaway with the patch stack and USB-C cable](renders/hex_a1b_module_cutaway.png)

**Exploded module** — front housing, passive patch/PCB, driven patch, active PCB, radio/switch region, rear housing and USB-C stack:

![HEX-A1b exploded module showing the 4-layer patch stack and rear radio housing](renders/hex_a1b_module_exploded.png)

**Ring sector** — 8 nodes × 3 rows with USB-C receptacles and the cable on one module, showing the tangential routing:

![HEX-A1b ring sector with a tangential USB-C cable](renders/hex_a1b_ring_sector.png)

**Full ring** — 48 nodes × 23 rows, 915.4 mm module-centre diameter, 1.212 m housing envelope:

![HEX-A1b full ring with 1,104 hex modules](renders/hex_a1b_full_ring.png)

```sh
# script is copied to Chimera, then run there:
"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe" -b -P hex_a1b_renders.py -- <output_dir> cutaway
# modes: detail, cutaway, exploded, sector, full
```

Other Blender entries: [script](blender/hex_a1b_renders.py) · [full ring render](renders/hex_a1b_full_ring.png) · [sector](renders/hex_a1b_ring_sector.png) · [cutaway](renders/hex_a1b_module_cutaway.png) · [exploded](renders/hex_a1b_module_exploded.png).

## CAD and DRC status

| File | Purpose / state |
|---|---|
| [RingLab-HEX-A1b.solidcraft](cad/RingLab-HEX-A1b.solidcraft) | Full 48 × 23 = 1,104-module ring, 9,936 bodies, USB-C body and rear cutout on every module |
| [RingLab-HEX-A1b-detail.solidcraft](cad/RingLab-HEX-A1b-detail.solidcraft) | One module plus a five-segment USB-C cable and plug overmoulds |
| [HEX-A1b-active.kicad_pcb](cad/HEX-A1b-active.kicad_pcb) | 56 mm hex active board draft: annulus radio, 31.1 mm B.Cu patch, radius-8 feeds, local crystal, tangent USB-C |
| [hex-a1b-active.txt](cad/hex-a1b-active.txt) | Latest KiCad DRC report |
| [HEX-tile.kicad_pcb](cad/HEX-tile.kicad_pcb) / [HEX-passive.kicad_pcb](cad/HEX-passive.kicad_pcb) | A0 antenna tile and passive resonator, both 56 mm / 31.1 mm, **DRC clean (0 violations, 0 unconnected)** |
| [RingLab-HEX-A1.solidcraft](cad/RingLab-HEX-A1.solidcraft) | Earlier 52 mm housing / 48 mm PCB, 48 × 25 = 1,200-node cost comparison |
| [RingLab-HEX64.solidcraft](cad/RingLab-HEX64.solidcraft) | Earlier A0 64 × 23 = 1,472-node assembly |
| [hex_a1b_solidcraft.py](cad/hex_a1b_solidcraft.py) | A1b SolidCraft generator (mode `detail` adds the cable) |
| [hex64.py](cad/hex64.py) / [hex_solidcraft.py](cad/hex_solidcraft.py) / [hex_a1_solidcraft.py](cad/hex_a1_solidcraft.py) | A0 and A1 board/assembly generators |
| [hex_analysis.py](hex_analysis.py) / [summary.json](results/hex/summary.json) / [trade.csv](results/hex/trade.csv) | Reproducible cavity, stack, polarization and PSF models |

### A1b active board: not orderable yet

The active board is adapted from the Mag60D Tile. It now has:

- a 56 mm hex outline and a 31.1 mm driven hex patch on B.Cu;
- the two PATCH feed vias moved from radius 5.37 mm to **radius 8 mm at ±45°**;
- the local 40 MHz crystal and load network routed to U1;
- USB-C moved to the rear face with the mating axis tangent to the ring.

KiCad DRC currently reports **19 violations and 19 unconnected pads**:

- copper edge clearance: 13;
- silkscreen clipped by board edge: 1;
- silkscreen over copper: 1;
- dangling tracks: 3;
- dangling via: 1;
- unconnected: D+ ×2, D− ×2, CCA, CCB, VBUS ×4, GND ×7, 3V3 ×2.

The remaining work is the USB/CC/VBUS/GND interface routing, moving the right-edge passives and the old bottom-right VBUS track inward to satisfy the hex-edge clearance, and cleaning the dangling items. The crystal XP/XN nets are routed and are no longer unconnected. There is **no independent schematic or ERC** for the active board; component values, crystal load capacitors, RF launches, switch loads, ground continuity, USB impedance/ESD and cable fit still need review before ordering.

The two A0 antenna coupons remain DRC clean and are the first boards to order for bench coupons. The full ring CAD still needs the hub/backplane, its harness/pogo connections and the reference distribution; those are not in the current ring assembly.

## Model results

All HEX results below are **first-order analytical/scalar models**, not measured hardware and not full-wave FDTD. They rank ideas and set bench targets. The P0 validation is an archived solver cross-check; P2 is the only full-wave antenna validation. The synthetic tomography test then uses its own Born forward data; it is not a cross-check against measurement.

### Array and point-spread function

Scalar phase-only model with all ordered TX/RX pairs, 81 tones over 2.400–2.480 GHz, 23 static rows. The same model predicts the saved P0 fixed-ring result (136.9 / 32.5 mm predicted vs 136.4 / 32.9 mm saved, vertical / horizontal).

| Array | Horizontal FWHM | Vertical FWHM | Array size | Ring diameter | Equal two-target split (V / H) |
|---|---:|---:|---:|---:|---:|
| P0 fixed ring, 32 boards, 4 rows | 32.9 mm | 136.4 mm | 128 patches / 256 ports | 800 mm | — |
| P0 translated ring, 31 poses | 35.4 mm | 40.3 mm | 128 patches / 256 ports | 800 mm | 72 / 60 mm |
| A0 HEX, 64 × 23 | 35.8 mm | 49.4 mm | 1,472 | 1,221.3 mm | 82 / 60 mm |
| A1 HEX, 52 mm, 48 × 25 | 38.9 mm | 39.5 mm | 1,200 | 793.4 mm | — |
| **A1b HEX, 60 mm, 48 × 23** | **38.1 mm** | **41.3 mm** | **1,104** | **915.4 mm** | **68 / 64 mm** |

A1b's 23 rows give a vertical PSF close to the 51.96 mm row pitch; the square-root-of-area aperture and 48-node ring set the horizontal width. The P0 translated ring still wins vertically because it mechanically translates through sub-row positions. If ~40 mm vertical FWHM is required at a larger ring diameter without translation, more rows (and more nodes) are needed. A1b's vertical split of 68 mm meets the ~72 mm P0 two-target benchmark; the horizontal split is 64 mm vs 60 mm.

Simultaneous coherent control gives transmit/receive array gain, multiple beams and motion robustness, but it does **not** improve these diffraction-limited FWHMs. The table is the ideal coherent limit. The [full trade table](results/hex/trade.csv) and [A1 note](docs/hex64/A1.md) show the cost/size trade-off; [A1b's PSF is in summary.json](results/hex/summary.json). In the CSV, `array_height_mm` is rows × row pitch; the physical housing envelope is larger.

### Cavity, stacked patches, polarization and bandwidth

- Hex fundamental mode: `k·W = 3.4621` across flats, equal-area `k·a_eq = 1.8177`, calibrated by 0.9946 to the P2 disk. The 31.1 mm hex patch is predicted at **2479 MHz**; 34 mm → 2272 MHz and 39 mm → 1986 MHz, so the old 34/39 mm handoff was badly detuned.
- Two-pole stack model (ideal Q = 30, R = 50 Ω, capacitive coupling from the parallel plate estimate):

| Wd / Wp / gap | Coupling | Worst S11, 2.400–2.480 GHz | Tones ≤ −10 dB |
|---|---:|---:|---:|
| 34 / 39 / 5 mm (old handoff) | 1.77 pF | −0.39 dB | 0% |
| **31.1 / 31.1 / 6 mm (A1b)** | **1.24 pF** | **−10.17 dB** | **100%** |
| 30.8 / 30.8 / 5 mm | 1.45 pF | −8.25 dB | 32% |
| 31.2 / 31.2 / 8 mm | 0.93 pF | −9.18 dB | 95% |
| 31.1 / 32.5 / 3 mm | 2.47 pF | −6.31 dB | 57% |

- One Q = 30 mode gives about 54–59 MHz at −10 dB; the optimised two-pole stack gives about 92 MHz. Covering 2.300–2.600 GHz (300 MHz) would need an effective Q of about 5.4 or three-plus resonances. **Keep 2.400–2.480 GHz as the primary band.** The model omits the passive 1.6 mm FR4 loading, finite dielectric thickness, the feed and the exact gap field; full-wave and bench validation remain.
- The six-probe A0 matrix has **rank 2**, singular values 1.732 / 1.732, condition number 1.0: six feeds are two polarization modes, not six polarizations. At radius 8 mm, `J1(kr) = 0.403` vs `0.582` at the edge, about **48%** of edge-mode power, a reasonable 50 Ω feed region. The two slant probes are the A1/A1b implementation of that two-mode feed.

### USB Full-Speed and raw-IQ budget

At 80 MSa/s with ESP-SDR's 32-bit IQ word, 100 ms is **32 MB = 256 Mbit**:

| IQ format | 100 ms at 80 MSa/s | Time at 12 Mbit/s, best case | Fits in a 900 ms slot? |
|---|---:|---:|---:|
| 32-bit (ESP-SDR) | 32 MB | 21.3 s | **No** — 900 ms carries 10.8 Mbit = 1.35 MB |
| 20-bit (10 I + 10 Q) | 20 MB | 13.3 s | No |
| 16-bit (8 I + 8 Q) | 16 MB | 10.7 s | No |

The ESP32-C3 has roughly 400 KB SRAM, so it cannot buffer 32 MB; 1,104 nodes × 32 MB would be 35.3 GB per 100 ms frame. USB Full-Speed 12 Mbit/s is the signalling rate, not guaranteed bulk throughput. The practical path is **CSI/stepped-tone phase data** (small), on-node FFT/compression, or decimated IQ on an S3/S31-class part. A 100 ms decimated capture at 250 kSa/s × 32 bits is about 100 kB and transfers in ~0.07 s at 12 Mbit/s. A 10-minute slot makes the transfer of 32 MB possible (~21 s) but does not solve capture memory or the array-wide data volume.

For **normal USB-C** operation, D+/D− carry this digital data and control. For a private coherent reference, use a dedicated hub/backplane clock/REF distribution; SBU/SuperSpeed conductors are not guaranteed in ordinary USB-C cables and are unsafe to assume. The module must work as a normal USB 2.0 device and report whether coherent reference is present.

### Power, battery option and sensors

- ESP32-C3 TX peak is about **335 mA at 3.3 V (~1.1 W)**, RX about **80 mA (~0.26 W)**. A 48-node ring is roughly **12.7 W all RX**, **13.5 W with one TX and 47 RX**, and **53 W peak all TX**, before converter losses. A 48-node 1S2P 18650 pack (~22 Wh) would run ~1.5 h at 13 W or ~25 min at 53 W ideally; 25 rings at full TX would be tens of kW. Use USB/AC or staged operation for full coherent TX and short bursts for battery work.
- **Base recommendation: USB/backplane power at the ring hub, no battery per node.** A per-node pouch/JST/charger/protection adds dollars and many failure modes; an 18650 holder does not fit a 52 mm module and is better on the hub. Optional hub battery: **JST PH 2-pin** (C295747) + a 1S LiPo pouch + **TP4056** 1S charger (C382139) + a properly sized 5 V regulator. The **MT3608 (C84817) is only ~2 A** and is not sufficient for a 48-node ring at peak. The phase reference/clock must still be distributed.
- **QMA6100P** 3-axis accelerometer (LCSC C2887190, ~$0.27 @1k, ~20k stock) is a good optional IMU for tilt/vibration/orientation. It is not an absolute-position sensor; ring registration stays mechanical.
- A MEMS mic per 60 mm node has a half-wavelength at only **~2.9 kHz** (for 52 mm, ~3.3 kHz). It is useful for low-frequency audio-band work, not a 40 kHz sonar array: at 40 kHz the spacing is ~7λ. For audio-band beamforming use multiple mics per module or a denser acoustic tile. For 40 kHz, use piezo transducers (C242176, ~$1.22 @1k) and a much denser array; the C3 has no DAC, so drive a piezo via LEDC PWM/transistor. Candidate digital mics are ICS-43434 (I2S, C5656610, ~$2.82 @1k) and SPH0641LU4H-1 (PDM, ~$1.99).
- **OLED: hub-only.** One 0.91″ I2C OLED (HS91L02W2C01, C5248081, ~$1.41–1.66) can show ring/node status, reference lock, slot/link, temperature and power. One thousand per-node displays would cost ~$1.5k–2k, draw tens of amps if lit, add fragile glass/windows and I2C pins, and are not useful on inward-facing modules. Add an optional 4-pin I2C header on the hub; keep per-module displays DNP.

### LCSC/JLC part snapshot

Approximate prices and stock at the time of research; verify before ordering. Full notes: [A3](docs/hex64/A3-power-acoustic.md), [A4](docs/hex64/A4-usb-c.md), [A1](docs/hex64/A1.md), [manufacturing review](docs/manufacturing/review.md).

| Function | Part / LCSC | Approx. price | Notes |
|---|---|---:|---|
| MCU | ESP32-C3FH4 / C2858491 | $1.38–1.71 | ~22k stock; native USB FS |
| RF switch | BGS13SN8E6327 / C3312946 | ~$0.26–0.36 | **Stock only ~731 JLC / ~395 LCSC**; order reel or qualify a second source |
| 3.3 V LDO | AP2112K-3.3 / C51118 | ~$0.09–0.13 | ~50k stock |
| USB-C receptacle | C5184243 | ~$0.68–0.77 | ~2,835 stock; per-module in A1b, hub/backplane alternative open |
| 40 MHz crystal | Y1 3225 (part not yet selected) | — | Local fallback; confirm CL and load caps |
| IMU | QMA6100P / C2887190 | ~$0.27 @1k | Optional; ~20k stock |
| I2S MEMS mic | ICS-43434 / C5656610 | ~$2.82 @1k | Optional; verify stock; low-frequency use |
| PDM MEMS mic | SPH0641LU4H-1 | ~$1.99 | Optional; JLC stock ~1,076 |
| 40 kHz piezo pair | C242176 | ~$1.22 @1k | Separate dense ultrasonic front end |
| JST PH 2-pin | S2B-PH-SM4-TB / C295747 | ~$0.13–0.19 | Optional hub battery |
| 1S charger | TP4056 / C382139 | ~$0.07–0.10 | Optional hub 1S; not 2S |
| 5 V boost | MT3608 / C84817 | ~$0.04–0.05 | 2 A max; insufficient for full ring peak |
| 18650 holder | C2988620 | ~$1.25–1.43 | Hub option only if using 18650 |
| Hub OLED | HS91L02W2C01 / C5248081 | ~$1.41–1.66 | 0.91″ 128×32 I2C; hub only |
| 6-axis IMU alternative | QMI8658A / C3021082 | ~$1.01 @1k | Only if gyro orientation is needed |

### Coherence, hub and data plane

**Coherence is a system problem.** [ESPARGOS One](https://espargos.net/espargos-one/) demonstrates eight phase-synchronized ESP32s in a 4×2, dual-polarized 2.402–2.482 GHz array, with coherent 802.11 CSI, low-duty raw I/Q, and coherent TX/IQ beamforming/multiple beams. ESP-SDR supports ESP32-C3 and native USB. But the ESPARGOS firmware is closed, coherent transmit firmware is not publicly released, and the array requires a reference signal distribution plus per-channel calibration. ESP-SDR is receive-focused and open-source. A local 40 MHz crystal is not a substitute for a shared reference.

The ring hub must provide:

1. **Reference/clock distribution** with controlled lengths to every module and a calibration path; chain REF/clock between stacked rings with the same discipline.
2. **Calibration and digital beamforming** software, per channel and frequency/mode; CSI calibration and I/Q TX waveform replay. Coherent TX requires your own implementation and authorization.
3. **Power, data and control**: a wired backplane/pogo link is preferred over using 1,104 radios as a Wi-Fi mesh. Time-sharing the same half-duplex radio between sensing and ordinary Wi-Fi data in scheduled slots is possible; raw-I/Q mode is separate firmware and resets PLL/AGC state, so treat a mode/channel change as a new calibration segment. Do not expect a 10-minute slot per node to give a useful 1,104-node frame time; aggregate at each ring hub and use only a few uplinks.
4. **A practical RF plan**: 1,104 nodes at full TX cannot share one 2.4 GHz channel as a data network. Use Ethernet/PoE or a wired ring bus for data/power, an optional separate gateway radio at the hub, and staged or licensed coherent transmission.

**Amateur licence:** coherent TX and beamforming experiments in the 2.4 GHz amateur band are possible subject to your national band, EIRP, duty-cycle, callsign/content rules and equipment authorization; this is not legal advice. Verify limits and get any required authorization before transmitting. The phase reference/clock distribution remains mandatory; a licensed radio does not remove it. See [A2](docs/hex64/A2-coherent.md) and [A4](docs/hex64/A4-usb-c.md).

## Synthetic test pattern and reconstruction

The first end-to-end synthetic imaging test used the chosen **one A1b layer**: 48 nodes on a 457.7 mm module-centre ring, 2.400–2.480 GHz in 1 MHz steps (81 tones), and **all 48 × 47 = 2,256 ordered TX/RX pairs**. It generated and saved the empty reference and loaded field for every pair and tone: **182,736 complex samples** per ideal or noisy dataset.

The test target is a seeded irregular multi-lobe phantom inside the central 400 mm diameter. Its density varies smoothly and contains three denser inclusions and one rarefied inclusion. Density spans 0.03–0.89, corresponding to a peak relative-permittivity contrast of 13.4 % at `alpha = 0.15` per unit density. A 2.5 mm truth grid (20,108 pixels) generates the data; the inverse uses a 5 mm grid (5,024 unknowns), so it is not solving the identical fine-grid inverse problem. The forward and inverse are 2-D scalar Born models with exact line-source Green functions.

![Seeded A1b one-layer test phantom and 48-node ring](results/tomography/a1b_2d/phantom_geometry.png)

### Reconstruction results

Born + isotropic-TV reconstruction used density bounds [0, 1], TV smoothing `delta = 0.02`, and `lambda = 1e-6` for both cases. The noisy dataset adds complex noise on the scattered field at 20 dB SNR plus static per-port amplitude/phase calibration errors of 0.5 % / 0.5° on the empty and loaded fields. The 14-iteration L-BFGS-B solutions recovered the irregular shape, the multi-lobe outline and all four inclusions:

| Metric (200 mm evaluation disk) | Ideal reconstruction | Noisy reconstruction |
|---|---:|---:|
| NRMSE | **10.31 %** | **10.31 %** |
| Pearson correlation | **0.9892** | **0.9891** |
| Support IoU (x > 0.05) | **0.9334** | **0.9334** |
| Support IoU (x > 0.10) | 0.9544 | 0.9534 |
| Reconstructed peak (truth 0.890) | 0.854 | 0.852 |
| Mass relative error | +0.113 % | +0.092 % |
| Relative data residual | 0.499 % | 10.055 % |

![A1b ideal and noisy Born + TV reconstructions, truth and error maps](results/tomography/a1b_2d/reconstruction_comparison.png)

The ideal and noisy reconstructions are almost identical at this high channel count and 20 dB scattered-field SNR. The remaining ~10 % error is dominated by the 5 mm inverse grid versus 2.5 mm truth, TV smoothing and sub-grid detail, not by the particular noise draw. The noisy inversion's data residual (10.06 %) sits at the noise floor; the ideal residual (0.50 %) comes from the coarse/fine mismatch plus TV. The recovered density is slightly blurred at the object edge and slightly low at the densest inclusion. See the [line profiles](results/tomography/a1b_2d/profiles.png) and [channel-data figure](results/tomography/a1b_2d/channel_data.png).

This test is **2-D and linearised Born**, with no multiple scattering, housing, mutual coupling, multipath or full-wave validation; it is a testbed for the data pipeline and inverse, not a prediction of measured image quality. The full setup, assumptions, data dictionary and limits are in [A5](docs/hex64/A5-synthetic-testpattern.md).

![All ordered TX/RX channel data, ideal and noisy, at 2.440 GHz and example frequency responses](results/tomography/a1b_2d/channel_data.png)

**Collected data:** [measurements.npz](results/tomography/a1b_2d/measurements.npz) (empty/loaded/scattered, ideal/noisy, shape `(81, 48, 48)`, axes `[frequency, TX, RX]`), [channels.csv](results/tomography/a1b_2d/channels.csv) (all 2,256 ordered pairs), [frequencies.csv](results/tomography/a1b_2d/frequencies.csv), [phantom.npz](results/tomography/a1b_2d/phantom.npz), [reconstruction.npz](results/tomography/a1b_2d/reconstruction.npz), and [summary.json](results/tomography/a1b_2d/summary.json). The generator/reconstructor is the [tomography package](tomography).

## Torso slice with tissue dielectric properties

The next synthetic target is an **anatomy-like torso slice with published tissue dielectric values**. It is a 320 mm × 220 mm stylised chest/upper-abdomen section with skin, fat, muscle, lungs, heart muscle, blood, ribs, a vertebral body and a sternum. It is a geometric body model, **not a segmented patient CT**.

The relative permittivity and effective conductivity at 2.44 GHz come from the [IT'IS Foundation Tissue Properties Database](https://itis.swiss/virtual-population/tissue-properties/database/dielectric-properties/) (Gabriel dispersion model): skin 38.018 / 1.459 S m⁻¹, fat 10.824 / 0.267, muscle 52.742 / 1.732, lung 20.484 / 0.801, heart muscle 54.835 / 2.248, blood 58.280 / 2.536, cortical bone 11.387 / 0.392 and cancellous bone 18.560 / 0.802. The complex contrast is `χ = (εr − 1) + iσ_eff/(ωε0)`; values are held at their 2.44 GHz values over the 81-tone band.

![Stylised torso slice, tissue compartments and dielectric maps](results/tomography/a1b_body_2d/body_phantom.png)

### Empty-reference nulling and eight captures

The acquisition uses eight paired empty/loaded captures at all 81 tones and all 2,256 ordered TX/RX pairs. Each capture has independent receiver noise at 20 dB scattered-field SNR, a static 0.5 % / 0.5° per-port calibration error, and a common per-capture amplitude/phase drift of 2 % / 2°. The empty captures are used to subtract the direct field and to estimate receiver noise; the repeated captures are coherently averaged for denoising. The estimated empty-based noise is 0.1700 versus the true per-capture sigma 0.1716.

| Processing | Error vs noiseless scattered field |
|---|---:|
| Single capture, own-empty nulled | 14.69 % |
| Two-capture average | 10.45 % |
| Four-capture average | 7.44 % |
| **Eight-capture average, empty-nulled** | **5.34 %** |
| Eight-capture relative drift correction (tested, not selected) | 5.35 % |
| Noiseless reference | 0.00 % |

Relative per-capture drift correction (fitting each empty to the mean empty) did not improve over coherent averaging at eight captures, so plain mean-empty subtraction plus averaging is reported. A single matching empty alone adds a second noise draw: for this high-contrast body the scattered RMS is 1.716, much larger than the empty direct coupling 0.047, so the single-capture nulled data error (14.69 %) is higher than the raw loaded error (11.10 %, which still contains the direct term and is not a scattering-only dataset).

![Multi-capture denoising: data error and reconstruction NRMSE](results/tomography/a1b_body_2d/multicapture_denoising.png)

### Reconstruction and resolution limit

The inverse reconstructs two real maps, `Δεr` and `σ`, with the same complex-contrast Born model on a 5 mm grid, joint TV between the two contrast channels (`λ = 1e-5`, `δ = 0.02`) and L-BFGS-B for 200 iterations. The forward data are generated on a 2.5 mm grid.

![Torso reconstructions from single, eight-capture and noiseless data](results/tomography/a1b_body_2d/reconstruction_comparison.png)

| Case | Raw εr NRMSE | Raw σ NRMSE | 30 mm-block εr NRMSE | 30 mm-block σ NRMSE |
|---|---:|---:|---:|---:|
| Single capture, empty-nulled | 42.01 % | 47.73 % | 10.04 % | 14.45 % |
| **Eight captures, empty-nulled** | **39.49 %** | **41.69 %** | **8.76 %** | **11.23 %** |
| Noiseless reference | 39.19 % | 40.15 % | 8.34 % | 9.63 % |

![30 mm resolution-matched torso comparison](results/tomography/a1b_body_2d/resolution_matched.png)

The torso support is recovered (IoU 0.912 at εr > 2), with the high-permittivity heart/mediastinum and smoothed lung regions visible, but skin, fat, ribs and organ boundaries are below the resolution of one 48-node layer. Even noiseless data leave ~39–40 % raw 5 mm error; the 32.2 mm FWHM single-layer PSF sets the limit. At 30 mm resolution the eight-capture reconstruction is within 0.4 percentage points of the noiseless εr error and 1.6 points for σ.

**Repeated captures improve denoising, not anti-aliasing.** Identical captures add no new spatial or frequency samples; they only reduce receiver noise. The ring pitch is 59.87 mm versus a free-space half-wavelength of 60.44–62.46 mm, and the 1 MHz tone step has a 149.9 m unambiguous range, so the outside field is not range- or ring-aliased at this geometry. The 32.2 mm single-layer PSF is the limiting resolution; more nodes/rows, mechanical scanning or higher bandwidth would be required to improve it.

**This remains a high-contrast linearised Born test.** Real tissue multiple scattering and attenuation are not included; the 13–57 permittivity contrast is far outside the weak-scattering regime. It is a data-processing and geometry stress test, not a clinical result. Full details, tissue table and limits are in [A6](docs/hex64/A6-body-slice.md).

**Collected torso data:** [measurements.npz](results/tomography/a1b_body_2d/measurements.npz) (8 empty + 8 loaded captures, shape `(8, 81, 48, 48)`, plus single/multi/drift-corrected nulled data), [body_phantom.npz](results/tomography/a1b_body_2d/body_phantom.npz), [reconstruction.npz](results/tomography/a1b_body_2d/reconstruction.npz), [summary.json](results/tomography/a1b_body_2d/summary.json), [tissue_properties_2440MHz.csv](results/tomography/a1b_body_2d/tissue_properties_2440MHz.csv), and [channels.csv](results/tomography/a1b_body_2d/channels.csv). The profile plot is [profiles.png](results/tomography/a1b_body_2d/profiles.png).

## Frequency sweep constraints

The 81-tone, 1 MHz-spaced grid used above is a **synthetic ideal**, not a native ESPARGOS WiFi mode. The practical options are:

- **Native WiFi CSI:** 20 MHz HT20 (56 measured tones) or 40 MHz HT40 (114 tones) at a channel centre. ESPARGOS One uses channels 1–13 (centres 2.412–2.472 GHz); switching channel is a separate acquisition and requires re-calibration. A realistic coverage plan is four non-overlapping HT20 channels (1, 5, 9, 13) or three overlapping HT40 channels near 2.422/2.442/2.462 GHz.
- **ESP-SDR raw I/Q:** accepts arbitrary whole-MHz tuning, and the C3 vendor tests received from 1850 through 2650 MHz, so an 81 × 1 MHz stepped sweep is technically possible. It is low-duty, receive-only in the open path, and calibration must be repeated at each frequency; returning to an earlier frequency does not restore its previous RF phase.

So frequency sweeping is possible as a **series of calibrated frequency/channel acquisitions**, but not as a seamless phase-coherent 1 MHz sweep. Every step also needs the shared clock/reference from the hub; the local-crystal fallback cannot supply it. Closing the 80 MHz gap by adding subcarriers (312.5 kHz spacing) does not increase total bandwidth and therefore does not, by itself, improve diffraction-limited resolution.

The Born-only frequency-plan test is now complete on the weak A5 phantom ([A9](docs/hex64/A9-frequency-sweep-multitx.md)):

| Plan | Channel captures | Unique tones | Span | PSF FWHM | 20 dB noisy NRMSE | 48-node frame, 100–500 slots/s |
|---|---:|---:|---:|---:|---:|---:|
| Ideal 81 × 1 MHz | 1 (not native) | 81 | 80.0 MHz | 32.22 mm | 10.31 % | 7.8–38.9 s as raw-IQ steps |
| HT20 channel 7 only | 1 | 56 | 17.5 MHz | 32.19 mm | 10.35 % | 0.10–0.48 s |
| 4 × HT20 | 4 | 224 | 77.5 MHz | 32.19 mm | 9.93 % | 0.38–1.92 s |
| HT40 one channel | 1 | 114 | 36.25 MHz | 32.19 mm | 9.99 % | 0.10–0.48 s |
| 3 × HT40 | 3 | 242 (342 raw) | 76.25 MHz | 32.19 mm | 9.90 % | 0.29–1.44 s |

For this weak phantom, WiFi channelisation works: even one 20 MHz channel gives essentially the same reconstruction as the synthetic 81-tone ideal. The multi-channel plans recover a small noise/robustness gain (noisy NRMSE 9.9 % vs 10.35 %), but the PSF is unchanged at ~32.2 mm — extra tones do not add resolution at this fractional bandwidth. The ideal 81 × 1 MHz plan is also much slower if implemented as raw-IQ steps, so channel-wise captures are the practical choice. The comparison used noiseless plus 20 dB noisy data with per-port 0.5 % / 0.5° calibration errors.

![Frequency plans and WiFi channel coverage](results/tomography/a1b_frequency_plans/frequency_plans.png)

![A5 reconstructions from the ideal and WiFi-channelised plans](results/tomography/a1b_frequency_plans/reconstruction_comparison.png)

![Noiseless and noisy NRMSE for each frequency plan](results/tomography/a1b_frequency_plans/frequency_metrics.png)

Data: [frequency-plan measurements](results/tomography/a1b_frequency_plans) and [summary](results/tomography/a1b_frequency_plans/summary.json).

## Coherent multi-TX illumination

“Multiple channels at once” was tested as **simultaneous coherent transmit antennas on one bonded 40 MHz HT40 channel** (two bonded 20 MHz channels, 114 tones at 2.442 GHz centre). Each of 48 TX nodes gets a complex phase/amplitude weight; all TX fields interfere at the object and form the more complex incident patterns below. The 48 RX ports record the combined field.

![Incident fields for coherent multi-TX illumination](results/tomography/a1b_multitx/illumination_patterns.png)

This is an idealised full-duplex/bistatic test. The current one-ring A1b node is half-duplex with one radio; it cannot transmit and receive at once. A separate receive aperture, or a TDD split that records only cross-links per snapshot, is required. HT40 itself uses two bonded 20 MHz channels simultaneously; a single C3 RF chain still cannot generate different WiFi channel centres (1/5/9/13) at once.

| Illumination | Data count | Patterns | 5 mm NRMSE | Support IoU |
|---|---:|---:|---:|---:|
| Sequential 48 TX | 262,656 | 48 | 10.32 % | 0.933 |
| 8 angular harmonics | 43,776 | 8 | 20.06 % | 0.665 |
| 16 angular harmonics | 87,552 | 16 | 9.34 % | 0.945 |
| 48 harmonics (full rank) | 262,656 | 48 | 10.34 % | 0.933 |
| 8 random phases | 43,776 | 8 | 11.99 % | 0.916 |
| **16 random phases** | **87,552** | **16** | **10.02 %** | **0.936** |
| 24 random phases | 131,328 | 24 | 10.21 % | 0.934 |
| 16 phase-conjugate focuses | 87,552 | 16 | 10.68 % | 0.928 |

![Sequential and simultaneous multi-TX reconstructions](results/tomography/a1b_multitx/reconstruction_comparison.png)

The illumination fields show the expected interference: concentric all-in-phase fringes, an angular-momentum vortex, random speckle-like patterns and a focused spot. Eight low-order harmonics are not enough (20.1 % NRMSE), while eight random patterns — which contain high angular modes — already reach 12.0 %. **Sixteen simultaneous patterns need one-third of the sequential data and recover A5 at roughly the sequential quality**: random 16 gives 10.02 %, focus 16 gives 10.68 %, and harmonic 16 gives 9.34 %. The harmonic-16 case being slightly lower than the full baseline at this fixed TV weight is a regularization effect, not super-resolution. The full-rank 48-mode basis gives 10.34 %, essentially the sequential baseline. A separate RX aperture with 16 simultaneous pattern slots could reduce the 48-slot acquisition by ~3× (32–160 ms versus 96–480 ms at 100–500 slots/s), but that hardware path is not current A1b.

Complex multi-TX patterns are therefore useful for shaped illumination, coding and compressed acquisition; they do not create new k-space or exceed the ~32 mm PSF. This test is noiseless and uses the weak A5 phantom. Noise and high-contrast tissue remain to be tested. Data: [multi-TX outputs](results/tomography/a1b_multitx) and [summary](results/tomography/a1b_multitx/summary.json).

## Capture timing, motion and superresolution

The current architecture is half-duplex per node, so a full channel matrix is a **rolling sequence of TX slots**: one node transmits while all other nodes receive the same packet and its 20/40 MHz OFDM tones simultaneously. That one-TX/all-RX packet is the only true global snapshot. A 48-node layer needs 48 such slots; the 1,104-node ring needs 1,104. A 1,104-node all-TX global shutter is not a current A1b capability. A separate bistatic TX/RX aperture could capture cross-links synchronously, but that is a different architecture and does not produce the within-TX/within-RX pairs.

Using an optimistic **100–500 TX slots/s** planning envelope (to be replaced by an ESPARGOS `speedtest` measurement), and ignoring TX-role switching and backhaul:

| Frame, one polarization | 48-node layer | 1,104-node ring |
|---|---:|---:|
| One channel (20/40 MHz) | 0.10–0.48 s → 2.1–10.4 Hz | 2.2–11 s → 0.091–0.45 Hz |
| 4 × HT20, ~80 MHz | 0.38–1.9 s → 0.52–2.6 Hz | 8.8–44 s → 0.023–0.11 Hz |
| 4 × HT20, both polarizations | 0.77–3.8 s → 0.26–1.3 Hz | 17.6–88 s → 0.011–0.057 Hz |

The full matrix at one HT40 channel is about 2.06 MB for the 48-node layer and 1.11 GB for 1,104 nodes at complex32, single polarization; backhaul and channel-switch time can dominate. The A1b hub is not designed yet.

For a 48-node multi-channel frame (0.4–1.9 s), the torso can move significantly within one frame; the full 1,104-node frame spans several breaths. Breathing of 5–10 mm gives roughly **0.5–1.0 rad** of two-way phase change at 2.44 GHz, so motion must be gated, segmented or motion-corrected. A 5 mm shift is only about 15 % of the 32 mm PSF, but its phase effect is large.

**Sub-pixel motion is not free super-resolution.** A rigid translation in the linearised Born model only adds a phase ramp to the object's spatial spectrum; it does not add k-space support beyond the 32 mm PSF. Multiple frames can help SNR, motion estimation, gating and motion-compensated averaging. Non-rigid motion could in principle be exploited with a 4D motion-resolved model, but unknown natural breathing/heart motion is more likely to create artifacts than beat the diffraction limit. Motion also does not remove *static* standing waves from the ring/room (use empty reference, calibration and frequency diversity); body-related standing waves get only partial decorrelation from mm-scale motion. The current Born torso model has no multiple scattering/standing waves, so their removal needs a later high-contrast full-wave or explicit multipath model. The detailed timing table, phase calculations and proposed Born motion test are in [A8](docs/hex64/A8-timing-motion.md).

## Earlier P0/P2/P3 work

These remain the historical and calibration foundation. The active HEX direction does not invalidate them; the P2 antenna is still the last full-wave-validated element.

### P2 square antenna prototype

The selected P2 prototype has **28.7 mm square patches, 7.6 mm orthogonal feed offsets and 68.8 mm pitch**. Both Chimera finalist runs finished. Across 2.400–2.480 GHz the square achieved **−7.01 dB worst S11** and **−11.17 dB mean reflected power**; the 33.3 mm disk on its finest grid achieved −4.99 dB worst S11 and −9.46 dB mean reflected power. Selection followed the requested worst-band objective.

![Completed finalist comparison](results/design/validation.png)

[Equation screening and bench procedure](docs/screening.md) · [Full comparison](results/design/validation.csv) · [Raw square result](study/square2/setup.json)

The square still has one grid and the 8-port board, mask loading and bench validation remain pending. The 68.8 mm pitch and 50 mm width are retained for the P2/P3 ring. The historical P0 imaging studies use 61.4 mm pitch.

### P0 imaging model

Moving the ring matters most for vertical detail. In the ideal sweep, translating through 600 mm narrowed the centre point response vertically from 136 mm to 40 mm. Accounting for geometric spreading and dipole polarization gave a more conservative 50 mm estimate. The two-target test asks a harder question than imaging one point.

| Experiment at the centre | Horizontal | Vertical |
|---|---:|---:|
| Fixed ring, 81 tones, point width at half power | 32.9 mm | 136.4 mm |
| Translated, 81 tones, point width at half power | 35.4 mm | 40.3 mm |
| Translated, 2.442 GHz, vector dipole point width | 34.1 mm | 50.2 mm |
| Translated, 81 tones, first passing separation of equal coherent points | 60 mm | 72 mm |

The last row requires a 3 dB valley below the weaker peak with both peak positions within 8 mm of the true points. This is a noiseless, perfectly calibrated in-air reference; it says little about penetration in lossy materials. For a first bench test use a 400 mm diameter by 400 mm tall central cylinder and compare repeated measurements against [axial](results/vector.csv) and [radial](results/radial.csv) predictions.

![P0 point profiles, two-target test, off-axis sensitivity and initial antenna trials](results/overview.png)

### Historical 32-node C3 prototype

The previous ring held 32 tangent boards at an 800 mm face diameter with four square patches per 50 × 250 mm PCB and eight feeds at 68.8 mm vertical pitch. One ESP32-C3FH4 per board selected one of the eight feeds through a SKY13418-485LF; the board had a centred rear USB-C through a side recess. Its four-layer stack used L3 as the patch return and kept L2 clear under the patches. This is superseded by the HEX A1b modular/annulus architecture but its KiCad boards, DRC reports and manufacturing review remain useful reference.

| File | Purpose |
|---|---|
| [C3 active KiCad board](cad/C3-active.kicad_pcb) and [project rules](cad/C3-active.kicad_pro) | Previous 32-node active board; open together to inspect routing, planes, pads and constraints |
| [Exposed copper board](cad/C3-exposed.kicad_pcb) · [Rules](cad/C3-exposed.kicad_pro) · [Render](cad/exposed.png) · [DRC](cad/exposed.txt) | Matched comparison with the masked board |
| [SolidCraft assembly](cad/RingLab.solidcraft) | Previous board arrangement and rail geometry |
| [Front](cad/front.png) · [Rear](cad/rear.png) · [Pin map](cad/connections.csv) | Component placement and connectivity |
| [DRC report](cad/refill.txt) | Geometric and connectivity checks on the assigned board nets |
| [Geometry parameters](cad/parameters.json) | Disk and probe dimensions used by the board generator and drawing |
| [P0 snapshot](https://github.com/sawaiz/radarTomography/tree/ringlab-p0) | Original active layout, model and first full-wave trials |

![Previous 32-node ring with inward-facing patches, two rails and rear electronics](cad/RingLab.png)

The previous board has no independent schematic or ERC; KiCad DRC cannot check design intent. Verify RF launches, inactive switch loads, ground continuity, USB impedance and ESD, power integrity, crystal layout, thermal pads, via treatment, pin orientation and cable fit before ordering. The SolidCraft parts are simplified envelopes; fasteners, strain relief and the translation stage still need mechanical design. Keep the common 3.3 V supply: the ESP32-C3 minimum is 3.0 V, and the SKY13418's control input needs a level shift (the old 10 kΩ / 15 kΩ dividers target ~1.98 V). Check timing and noise margins on the bench. A1b's BGS13SN8 replaces that switch.

### What the P0 data processing does

1. Excite one port and exclude receive choices on the transmitting radio. The P0 ring has 63,488 ordered channels per frequency, or 31,744 reciprocal pairs with identical linear terminations.
2. Sweep 2.400–2.480 GHz in 1 MHz steps in simulation. The 81 tones, 31 translations and all directions give 159,418,368 complex samples. Scan profiles accumulate all contributions without storing a dense 31-pose signal cube.
3. Subtract the empty field from the loaded field after complex calibration. Apply conjugate propagation phases from transmitter to test point and back to receiver; sum coherently and plot squared magnitude. [Model assumptions and equations](docs/history/P0.md) describe the two-bead phantom and array indexing.
4. Test for phase drift, false peaks, motion sensitivity and clipping. The modelled bead signal is about 67 dB below the RMS direct field. Try a stronger reflector before attempting the dielectric phantom.

![Transmitted, received and background-subtracted simulated voltage](results/signals.png)

**Can frequency scanning help?** Yes, if phase survives switching and tuning. The [sweep and beat experiment](docs/interferometry.md) shows why a pilot is important and how path precision differs from target separation. [ESP-SDR](https://github.com/ESPARGOS/esp-sdr) documents receive capture. The coherent source and phase reference still need bench validation; a sample rate alone does not demonstrate a coherent sweep.

## Reproduce the results

Use Python 3.11 or newer. These commands restore the earlier channel archives without needing a field solver, verify them, regenerate the P0/interferometry/screening reports, and run the HEX analytical models:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python channels.py restore
python checks.py
python interferometry.py
python report.py
python screen.py
python shortlist.py
python hex_analysis.py
python cad/check.py
python drawings.py
```

On Windows use the virtual environment's `python.exe`. The [test guide](docs/tests/README.md) covers regeneration, the openEMS campaigns, KiCad checks and what counts as a pass. Numerical studies were run on Chimera. Machine-specific connection details are unnecessary to reproduce the scripts.

Rebuild the A1b 3D files with the project venv:

```sh
.venv/bin/python cad/hex_a1b_solidcraft.py detail
.venv/bin/python cad/hex_a1b_solidcraft.py 12 11
```

The active-board DRC report is generated with KiCad 10:

```sh
kicad-cli pcb drc --refill-zones --exit-code-violations -o cad/hex-a1b-active.txt cad/HEX-A1b-active.kicad_pcb
```

Regenerate and validate the synthetic 2-D test (about 31 s on the local Mac):

```sh
.venv/bin/python -m tomography.run_a1b_2d --out results/tomography/a1b_2d
.venv/bin/python -m tomography.check
```

Regenerate and validate the torso eight-capture test (about 95–105 s on the local Mac):

```sh
.venv/bin/python -m tomography.run_a1b_body_2d --out results/tomography/a1b_body_2d
.venv/bin/python -m tomography.check_body
```

Regenerate and validate the Born channelized frequency-plan and coherent multi-TX tests (about 5–6 min):

```sh
.venv/bin/python -m tomography.run_a1b_frequency_plans --out results/tomography/a1b_frequency_plans
.venv/bin/python -m tomography.run_a1b_multitx --out results/tomography/a1b_multitx
.venv/bin/python -m tomography.check_frequency_plans
.venv/bin/python -m tomography.check_multitx
```

## What to build and validate next

1. **Finish the A1b active board**: route D+/D−, CC1/CC2, VBUS and GND to the tangent USB-C; fix the hex-edge clearances and dangling copper; add the schematic/ERC; confirm the crystal load capacitors and BOM. Re-run DRC and order the DRC-clean tile/passive coupons for bench characterization.
2. **Design the ring hub** before finalizing the ring mechanics: scaled 5 V power, data/backplane or pogo link, reference/clock distribution with controlled delays, calibration injection, control, optional JST/pouch battery, and the hub OLED. Decide whether every module keeps a USB-C or whether USB-C lives only at the hub.
3. **Validate coherence on the bench**: two radios first, then an 8-node cluster, then one 48-node ring. Measure phase drift over the scan, calibrate with a reference target, compare measured PSF and array gain against the scalar model. Use an ESPARGOS One Core Kit as a reference for coherent CSI/TX if possible.
4. **Full-wave the 31.1/31.1/6 mm stack and two-probe feed** with mesh convergence, housing and switch/feed loads. Do not run the full 23-layer ring in FDTD.
5. **Only then scale** to 23 rows (1,104 nodes) and full coherent transmit. The local crystal fallback gives normal USB-C operation now; shared reference + calibration is the gate for coherent imaging.
6. **Extend the synthetic test** from this 48-node 2-D layer to multi-layer 3-D data/reconstruction, replace the stylised torso with a licensed segmented body model, and add a nonlinear/full-wave forward for the high-contrast tissue case. The openEMS installation on Chimera makes a reduced full-wave comparison possible; the current torso result is linearised Born and resolution-limited.
7. **Extend the Born frequency/multi-TX tests before EM**: add 20 dB noise, phase drift and per-pattern calibration error to the coherent multi-TX case; repeat it on the torso; test the raw-IQ stepped 1 MHz sweep that A9 did not simulate; and decide the separate-RX-aperture or TDD group-split hardware path. Only then use full-wave EM for the high-contrast tissue stack and shielding.
8. **Run a Born-only motion model** with a 48-node layer: per-slot respiratory/cardiac displacement (rolling shutter), frame-to-frame drift, motion-compensated averaging and gating. Check that the PSF stays ~32 mm and that only noise/motion artifacts improve. Static standing-wave removal should be tested separately with a clutter model or full-wave.

The [original reference package](RingLab/README.md), [updated handoff](ringlab_export/README.md) and [historical purchasing estimates](ringlab_export/purchasing.md) are preserved for context. Earlier passive VNA boards and their fabrication previews are separate from the C3 and HEX designs.

[Electronics review and JLC parts costs](docs/manufacturing/review.md) · [Board construction cost comparison](docs/manufacturing/construction.md). The JLC/LCSC prices above are a stock/price snapshot, not a quote; verify before ordering.
