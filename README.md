# RingLab · microwave tomography

**How much detail can a ring of inexpensive radios recover?** RingLab is a bench project for phase-coherent microwave tomography with low-cost 2.4 GHz ESP32 radios and modular antennas. The current physical baseline is **HEX-A1b**: 48 hexagonal modules around a ring, 23 staggered rows, **1,104 modules**, with the radio in the hex annulus and a two-feed switched patch.

> **Status:** A1b module/ring CAD, the 3D assembly and renders are complete; the idealised array/antenna model exists. **No HEX full-wave solve or fabricated HEX hardware exists yet**, the active PCB is not orderable, and the ring hub (power, data and phase reference) is not designed. The 28.7 mm square P2 antenna remains the last full-wave-validated antenna and is the calibration anchor for future work.

[Navigation: A0](docs/hex64/A0.md) · [A1](docs/hex64/A1.md) · [A1b CAD/renders](docs/hex64/A1b-cad-renders.md) · [A2 coherence](docs/hex64/A2-coherent.md) · [A3 power/sensors](docs/hex64/A3-power-acoustic.md) · [A4 USB-C](docs/hex64/A4-usb-c.md) · [Renders](#renders) · [CAD and DRC](#cad-and-drc-status) · [Results](#model-results) · [Reproduce](#reproduce-the-results)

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

All HEX results below are **first-order analytical/scalar models**, not measured hardware and not full-wave FDTD. They rank ideas and set bench targets. The P0 validation is the only archived simulation cross-check here; P2 is the only full-wave antenna validation.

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

## What to build and validate next

1. **Finish the A1b active board**: route D+/D−, CC1/CC2, VBUS and GND to the tangent USB-C; fix the hex-edge clearances and dangling copper; add the schematic/ERC; confirm the crystal load capacitors and BOM. Re-run DRC and order the DRC-clean tile/passive coupons for bench characterization.
2. **Design the ring hub** before finalizing the ring mechanics: scaled 5 V power, data/backplane or pogo link, reference/clock distribution with controlled delays, calibration injection, control, optional JST/pouch battery, and the hub OLED. Decide whether every module keeps a USB-C or whether USB-C lives only at the hub.
3. **Validate coherence on the bench**: two radios first, then an 8-node cluster, then one 48-node ring. Measure phase drift over the scan, calibrate with a reference target, compare measured PSF and array gain against the scalar model. Use an ESPARGOS One Core Kit as a reference for coherent CSI/TX if possible.
4. **Full-wave the 31.1/31.1/6 mm stack and two-probe feed** with mesh convergence, housing and switch/feed loads. Do not run the full 23-layer ring in FDTD.
5. **Only then scale** to 23 rows (1,104 nodes) and full coherent transmit. The local crystal fallback gives normal USB-C operation now; shared reference + calibration is the gate for coherent imaging.

The [original reference package](RingLab/README.md), [updated handoff](ringlab_export/README.md) and [historical purchasing estimates](ringlab_export/purchasing.md) are preserved for context. Earlier passive VNA boards and their fabrication previews are separate from the C3 and HEX designs.

[Electronics review and JLC parts costs](docs/manufacturing/review.md) · [Board construction cost comparison](docs/manufacturing/construction.md). The JLC/LCSC prices above are a stock/price snapshot, not a quote; verify before ordering.
