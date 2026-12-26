# RingLab P0 · 800 mm active ring

**Decision for the bench** — prove repeatable complex measurements with two radios before committing to a 32-board build. Keep vertical translation. The trial antenna still needs tuning and the C3 transmit and phase-reference scheme needs demonstration.

The design follows the later [C3 handoff](ringlab_export/README.md) and the user's 800 mm, 32-board, active-module and SolidCraft choices. The two attached archives were used in place of the inaccessible private chat. The earlier [VNA32 notes](RingLab/README.md) describe a different instrument. The numbers below exclude every same-radio path.

[Resolution and match plots](results/overview.png) · [RF signals](results/signals.png) · [PCB](cad/C3-active.kicad_pcb) · [KiCad project settings](cad/C3-active.kicad_pro) · [SolidCraft assembly](cad/RingLab.solidcraft) · [Assembly preview](cad/RingLab.png)

## What fits and what resolves

The 32 boards stand tangent to a circle of radius 400 mm. Each carries four disks at z = ±30.7 and ±92.1 mm. Each disk has horizontal and vertical feeds. The polygon side is 78.79 mm, giving about 28.8 mm of unused facet width beside a 50 mm board. The nominal 800 mm dimension is at the board faces. The rails have a 794 mm bore and 824 mm outside diameter. The scanner moves as a unit from −300 to +300 mm in 20 mm steps. Its antenna centers span 784.2 mm over that motion.

| Center case | Horizontal FWHM | Vertical FWHM | First passing horizontal pair | First passing vertical pair |
|---|---:|---:|---:|---:|
| Fixed, 81 tones, scalar | 32.88 mm | 136.37 mm | 54 mm | None through 100 mm |
| Translated, 81 tones, scalar | 35.43 mm | 40.31 mm | 60 mm | 72 mm |
| Fixed, 2.442 GHz, vector dipoles | 33.21 mm | 137.11 mm | — | — |
| Translated, 2.442 GHz, vector dipoles | 34.06 mm | 50.17 mm | — | — |

The point width is the main lobe's full width at half power. The pair test uses two equal, in-phase points 10 to 100 mm apart in 2 mm steps. On a ±120 mm line with 1 mm sampling, the two highest interior peaks must be within 8 mm of the respective true positions with a valley at least 3 dB below the weaker peak. The first passing separation need not be a monotonic threshold. This test assumes exact complex phase, no noise and isolated targets. A single target can be localized more accurately than this width. Arbitrary shapes or dielectric properties may require much coarser spatial detail.

**First validation volume** — try a 400 mm diameter by 400 mm tall cylinder centered in the ring. At radius 200 mm and z = 200 mm the one-tone vector prediction is 35.1 mm radial, 34.3 mm tangential and 52.1 mm axial. On axis, vector axial width grows to 64.2 mm at z = 300 mm and 78.6 mm at 400 mm. A fixed ring loses axial resolution quickly. The selected volume is an engineering starting point from sparse cuts. No continuous volume guarantee or material penetration depth follows from these calculations. Measuring penetration requires a specific material, thickness, contrast, loss, receiver sensitivity and background stability.

- [Axial scan](results/aperture.csv) uses all 81 frequencies at the center and 2.442 GHz at other heights. Blank or NaN means the crossing or passing separation was outside the tested window. The outer maximum includes any main lobe still present beyond 60 mm.
- [Vector height results](results/vector.csv) and [radial checks](results/radial.csv) include geometric spreading, reactive field terms and both transverse feed directions for ideal electric dipoles. These are normalized matched-filter sensitivities. The vector and scalar runs differ in bandwidth and weights. Neither includes measured embedded patch patterns.
- [Early geometry sweep](results/widths.csv) tests diameters of 300, 609.19 and 1200 mm. Counts that fail the 50 mm facet-width test were skipped. At 1.2 m, 128 boards have just 29.46 mm per facet. At 800 mm even 64 boards would require narrower modules or staggered tiers. The 80 mm pitch case is a mathematical comparison and needs a longer board.

## What was measured in simulation

Chimera ran Python 3.13, NumPy, SciPy and openEMS v0.0.36-93-g7b9cd51. The quick model sums the reciprocal one-way field products. In the scalar calculation the four physical positions per board carry equal weights, so duplicating the polarization labels changes only normalization. The full scalar Gram matrix is formed by squaring the single-leg inner product and subtracting the same-board contributions. The vector code contracts the three Cartesian components before subtracting those blocks. [Checks](checks.py) compare the factorization to explicit enumeration. The actual radios cannot sense every feed simultaneously.

**Channel records** — 256 ports give 63,488 directed interboard channels per frequency, or 31,744 reciprocal pairs under identical linear terminations. There are 5,142,528 complex samples per 81-tone pose and 159,418,368 per 31-height sweep. Only one pose is stored as explicit vector RF signals. The scan profiles accumulate measurements over all positions without materializing the full data cube.

The workspace file results/c3_32_800.npz holds arrays of shape [81,63488], indexed by f_Hz and zero-based rx,tx. Port index is board × 8 + disk × 2 + feed with bottom disk first and horizontal feed first. Board zero is at +y, increasing clockwise. The two axes are board right and down. Positions are in mm. The target consists of 6 and 5.2 mm radius beads at (45,−35,12) and (−45,35,−12) mm, relative permittivity 2.5−j0.025. The short-dipole approximation uses the free-space electric dyadic and quasistatic volume polarizability, first-order scattering and exp(+jωt). It omits re-radiation between antennas, switch and cable loss, bead interactions, room reflections, gain errors and noise. S_empty and S_loaded are approximate link transfers. Their complex difference is delta. Incident and outgoing waves use sqrt(W), 1 mW assumed incident, and a 50 Ω reference.

- [Example voltages](results/waveforms.csv) show one horizontal link between opposite boards at 2.442 GHz. The carrier is synthesized as √(2·50) Re[b exp(jωt)]. [Solver port voltages](results/board_voltage.csv) are the separate broadband FDTD pulse trial with port 3 excited.
- The RMS transfer across the synthetic channels was −31.43 dB direct and −98.35 dB scattered. A uniform small phase change of about 0.026° between empty and loaded scans would leave a direct-field residual of the same RMS size. This follows from the ratio of those amplitudes in radians for this specific phantom. Try a stronger reflector first. Calibration must suppress drift before weak-target results are credible.
- The [ESP32-C3 datasheet](https://documentation.espressif.com/esp32-c3_datasheet_en.pdf) describes 20/40 MHz Wi-Fi. [ESP-SDR](https://github.com/ESPARGOS/esp-sdr) lists C3 capture at 16, 40 and 80 MS/s over USB Serial/JTAG or UART and describes receive-only operation. Sample rate alone establishes neither usable bandwidth nor repeatable transmit phase. The 81 tones are a simulation grid. Verify the TX source, carrier-frequency drift, timing, fixed gain and phase after every TX/RX swap, channel retune and reset. Frequency-offset fitting cannot identify arbitrary packet phase. Use a known cable path with proper attenuation or an independent coherent receiver as a reference. If that test fails, evaluate differential power imaging separately.

## Full-wave findings and next runs

[Isolated element data](results/antenna.csv) and [board column](em/board/column.npz) are electric-field simulations with PEC metal, an effective homogeneous dielectric (εr 4.3, loss tangent 0.018 at 2.44 GHz), ideal point probes and 50 Ω inactive ports. The feed offset is 5.4 mm along each axis. These are simplifications of the PCB. The mesh approximates a circular disk by a polygon and a staircase. The switch, traces, recess, solder mask, holes, case, USB cable and surrounding boards are omitted.

| Trial | Match minimum | Reflection at 2.442 GHz |
|---|---:|---:|
| 33.3 mm, 1.8 mm lateral cells, 1.2 mm spacing | 2376 MHz | −3.04 dB |
| 32 mm, same grid | 2409 MHz | −7.06 dB |
| 32 mm, 1.08 mm cells, 1.2 mm spacing | 2480 MHz | −6.52 dB |
| 32 mm, 0.9 mm cells, 1.2906 mm spacing | 2504 MHz | −3.99 dB |
| Four 32 mm disks, port 3, coarse mesh | 2408 MHz | −6.39 dB |

The 71 MHz same-stack shift makes the absolute tuning uncertain. The last isolated trial changed both spacing and mesh, so its shift cannot be attributed to either change alone. At 2442 MHz the coarse board gave −32.7 dB to the other feed of the driven disk and −25.0 dB to the strongest adjacent disk port. Only one of eight board columns was run. The older em/single, empty1, empty2, sphere1 and sphere2 folders are Rev D benchmarks at the previous diameter. The opposing slant feeds are nearly orthogonal, making their tiny received signals a poor calibration reference. No 32-board full-wave result is claimed.

1. Run the fixed-geometry mesh, thickness-cell, box, air resolution and stopping tests in campaign.py. Require the predicted frequency shift to be small compared with the desired usable band before selecting a disk. Sweep feed and diameter again at a validated mesh.
2. Run all eight excitations with every other port matched. Check reciprocal error, largest singular value and residual energy. Substitute measured switch loads into b = (I − SΓ)⁻¹ S a_src. A reflective unused port changes embedded currents. Software can characterize repeatable mixing but cannot recover a lost measurement or undo clipping.
3. Add the real launches, return paths, board cutout, mask, finite copper and a second identical board at both 11.25° and 180°. Extract vector embedded fields with each load state. Compare background and loaded runs with identical meshes using a sphere, rod and two separated targets. Then test eight boards and use the validated fields in the 32-board solver. Compare with held-out measured targets.
4. Calculate noise-whitened mode spectra, repeat the two-target test with unequal weights and phase, and estimate sensitivity to calibration drift. Treat the present widths as optimistic reference calculations.

## PCB and assembly review

[KiCad DRC after refill](cad/refill.txt) returned zero violations and zero unconnected pads for the generated board and its assigned nets. This is a board-first routed study. There is no independent schematic or ERC. The [pin list](cad/connections.csv), [front](cad/front.png), [rear](cad/rear.png) and generator are included. Keep the .kicad_pro with the board. The structural check uses 0.15 mm clearance and minimum track width, 0.18 mm hole clearance and 0.25 mm minimum drill. Confirm fab limits before release.

- The 50 × 250 mm board uses the [JLC04161H-7628 example](https://jlcpcb.com/features/4-layer-pcb). L1 has the disks, L2 is kept clear under the disks, L3 is the RF return and L4 carries the rear components and RF traces. The effective L1–L3 distance used for the last trial is 0.2104 + 0.0152 + 1.065 = 1.2906 mm. Verify the actual laminate, impedance and plane continuity. The 0.34 mm feed runs, narrow launches and unequal paths need field solving.
- The ESP32-C3FH4 and SKY13418 share a candidate 3.3 V AP2112K supply. The [C3 operating table](https://documentation.espressif.com/esp32-c3_datasheet_en.pdf#page=55) specifies 3.0–3.6 V. The [switch datasheet](https://d1ehax0mqsd4rz.cloudfront.net/-/media/SkyWorks/Documents/Products/701-800/SKY13418_485LF_201712F.pdf?rev=bdd4e20cbea24a31ac4f11fe4ba4e5cf#page=4) gives 2.5–4.8 V supply and 1.35–2.70 V control high. R4–R6 at 10 kΩ over R7–R9 at 15 kΩ give 1.98 V nominal. Verify logic thresholds and settling on the assembled board. At 250 mA from 5 V, LDO dissipation is 0.425 W per board. Check thermal rise, burst droop and cable losses.
- Check pin 1, exposed pads and vendor land patterns independently, particularly the mirrored switch. The two probes on each disk share a DC net but have distinct RF routes. Validate connector clearance with an actual overmold. Add USB ESD protection and review the automatically routed USB pair, crystal, supply widths, bypass returns, via-in-pad treatment, C3 strapping and all matching values before ordering. L1 is a tuning placeholder and C13/C14 are optional. No fabrication release or parts purchase was made.
- The SolidCraft design contains 322 closed solids. Parameters Radius, Pitch and Disk control the board arrangement. The USB-C edge notch is 12 × 14 mm. The rail/bracket interfaces, simplified component envelopes and four Ø3.2 mm mounting holes per board are layout geometry. The rail attachment, fasteners, cable bends, translation mechanism and tolerance checks are outstanding. The copper color identifies the disks schematically.

## Reproduction

Run in the project root using NumPy 2, SciPy, Matplotlib, and for full-wave work the openEMS/CSXCAD Python bindings. The original cases and full logs are under em and logs. A local virtual environment is available in this workspace. The Chimera working directory is C:\Users\sawaiz\radarTomography. Each solver job needs a fresh output directory.

```sh
python quick.py
python aperture.py
python vector.py
python radius.py
python checks.py
python report.py
python dual.py tile em/jlc_repeat --diameter 32 --thickness 1.2906 --layers 4 --div 6
python dual.py board em/board_repeat --diameter 32 --tx 3
python campaign.py grid --folder study/grid
python campaign.py tune --folder study/tune
python campaign.py matrix --folder study/matrix
```

Campaign commands print planned jobs. Add --execute to run them after reviewing the previous stage. The common drive convention follows the [openEMS port documentation](https://docs.openems.de/en/latest/python/openEMS/ports.html). The same-volume field product approach is consistent with the [multistatic Born formulation](https://pmc.ncbi.nlm.nih.gov/articles/PMC12567845/). The original quick sweep's c3_8.npz and c3_32.npz used 609.19 mm. Regeneration now includes diameter in the filenames. The 800 mm file is c3_32_800.npz. The older signals.py and targets.json implement the historical VNA concept separately.

Rebuilding the KiCad study writes a new board and replaces edits. Use a working copy. Compile cad/routes.cpp with a C++20 compiler to cad/routes, run cad/board.py active under KiCad 10's Python with pcbnew, then repeat DRC. The generator points at the default macOS KiCad footprint libraries. The provided board can be opened directly.
