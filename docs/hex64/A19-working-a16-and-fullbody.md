# A19 — Working A16 revision, isolated tile pattern and the 64 × 32 full-body estimate

> Historical revision. The shared CAD and render links now show [A20 RF-only](A20-rf-only.md). For matching original files use commit `166a780`.

**Status, 28 December 2026.** The A16 CAD in the working tree has moved beyond
the formally selected 60/64 single-ring baseline. It now carries a **second
passive 2.4 GHz ring** and a complete two-piece PETG housing, using a
**64.4 mm** module pitch and a **362.844 mm** module-centre diameter for 16
nodes. This is the working revision, not a new frozen hardware release: no
second-ring bench data, no housing RF model, no schematic/ERC and no fabricated
ring exist. The earlier [A16](A16-ideal-c5-unit.md) 328.05 mm baseline and its
renders remain the record of the previously committed selection.

The new evidence is:

- a two-carrier, isolated-tile openEMS pattern at 2.44 and 5.80 GHz;
- 16 × 8 and 32 × 8 synthetic torso/forearm studies using the new non-overlapping
  geometry;
- one completed **low-band** native chest32 transmitter column and its empty
  reference, plus a high-band timing sample that is explicitly unusable for
  fields;
- a planning estimate and two labelled concept figures for a **64 × 32 =
  2,048-node** full-body array.

No full-body electromagnetic solve, reconstruction, hardware build or scan
exists. The 64 × 32 render is a visualisation of an array and a mannequin, not
a reconstructed patient.

## 1. Working geometry

The working stack extends the A16 selected unit outwards rather than changing
the RF apertures:

| Item | Value in the working CAD |
|---|---:|
| Nodes | 16 in one ring; 16 × 8 stack = 128 |
| Module pitch / housing | 64.4 mm pitch; 64 mm across-flats PETG housing, 0.4 mm print clearance |
| Inward reach | 16.37 mm total: 5.0 mm air + 0.8 mm driven carrier + 0.035 mm copper + 8.1 mm second gap + 0.8 mm passive carrier + 0.035 mm copper + 1.6 mm bezel |
| Module-centre diameter, 16 nodes | **362.844 mm** |
| Outer housing diameter, 16 nodes | **390.044 mm** (1.6 mm PCB + 10 mm cavity + 2 mm back wall) |
| Row pitch | 55.772 mm (hexagonal packing) |
| Outer height, 8 rows | 464.305 mm |
| 2.4 GHz | driven 42/22 mm ring on 60/22 mm carrier, plus a second passive 42/22 mm ring on its own 60/22 mm carrier |
| 5.8 GHz | 13 mm patch on the active board target face, inside the 22 mm aperture |
| Housing | `TopRadiatorShell` and `BottomElectronicsCover`, each a single printable PETG solid in the saved CAD |

The old A16 geometry used 64.0 mm pitch, 55.426 mm rows, 328.053 mm at the
module centres and a 461.880 mm eight-row envelope. Its 16 × 8 stack overlapped
the front housing by 3.447 mm. The working revision's larger radius and the
explicit second-carrier stack remove that overlap; the 16 × 8 bore is 330.104 mm
and the active-board diameter is 362.844 mm.

The second ring was described in [A16 §3–§4](A16-ideal-c5-unit.md) as the
optional element needed for the ideal 80 MHz, −10 dB 2.4 GHz match, with an
estimated **8.1 mm axial ring separation**. The working CAD's `Gap2 = 8.1 mm`
is the air gap from the driven-ring copper to the passive carrier face; after
the 0.8 mm carrier and copper, the modelled rings are at 5.8 and 14.735 mm,
about **8.94 mm** apart. That is not the same as the ideal 8.1 mm estimate and
has not been re-optimized. The coupled-resonator result is also not a
full-wave or bench verification of the stacked match, bandwidth or efficiency.
The 5.8 GHz parasitic patch was **not** added.

Files: [module CAD](../../cad/SAWAIZ-C5-60-module.solidcraft) ·
[16-node ring CAD](../../cad/SAWAIZ-C5-60-desktop.solidcraft) ·
[16 × 8 stack CAD](../../cad/SAWAIZ-C5-60-stack8.solidcraft) ·
[generator](../../cad/sawaiz_c5_60_desktop.py) ·
[top print part](../../cad/print/TopRadiatorShell.stl) ·
[bottom print part](../../cad/print/BottomElectronicsCover.stl) ·
[checks](../../checks_sawaiz_c5_60.py).

### Printable housing and concept PCB

The housing is a two-part mechanical concept: the top retains the 48 mm
across-flats RF opening, locates the two carriers and carries six M2-clearance
posts; the bottom is a vented electronics cover with a USB-C cable notch,
perimeter lip and six bosses. The STL and SolidCraft files are an engineering
concept. No printer, material coupon, tolerance stack or inlet/outlet
ventilation test has been run.

The KiCad 10 board is a **concept layout only**. It embeds the C5HR8 QFN48,
GD25Q128ESIG 16 MB QIO flash, MMC5983MA, H-bridge, two BGS12WN6 SPDTs and the
USB-C receptacle. The RF image plane, 13 mm patch, feeds and coil clearances
are drawn. KiCad reports **34 DRC violations and 22 unconnected pads**, with no
ERC flow and no schematic parity; the H8 flash pin mapping still needs a
datasheet check. It must not be ordered or represented as fabrication-ready.

![Concept C5HR8 active-board layout, front](../../renders/sawaiz_c5_60_hr8_pcb_front.png)

![Concept C5HR8 active-board layout, back](../../renders/sawaiz_c5_60_hr8_pcb_back.png)

Files: [concept PCB](../../cad/SAWAIZ-C5-60-HR8.kicad_pcb) ·
[generator](../../cad/sawaiz_c5_60_hr8_pcb.py) ·
[SVG](../../cad/SAWAIZ-C5-60-HR8.svg) ·
[DRC report](../../cad/sawaiz-c5-60-hr8-drc.json).

## 2. Isolated full-wave tile pattern

The single-tile model uses the working two-carrier stack: a 60 × 1.6 mm active
board, a 1.2906 mm ground spacing, a 44/17 mm image plane, the 13 mm patch, two
60/22 mm FR4 carriers (0.8 mm each), 42/22 mm copper rings at 5.8 and
14.735 mm from the active target face, and the outer ring passive. The 2.4 GHz
run drives the inner ring at one H feed; the 5.8 GHz run drives the patch at
one H feed. All conductors are ideal PEC, nominal FR4 properties are used, and
the 1 mm mesh has no convergence study. Feed clearances, vias, switches,
routing, coils, housing, neighbouring tiles, target and the 5.8 GHz parasitic
patch are omitted.

![A16 isolated single-tile electric-field patterns at 2.44 and 5.80 GHz](../../results/a16_pattern/pattern.png)

| Result | 2.44 GHz ring | 5.80 GHz patch |
|---|---:|---:|
| Peak direction | **0° from inward (bore axis)** | **48° from inward**, φ = 0° |
| On-axis (inward) level | 0.0 dB | **−10.54 dB** |
| Rear level | −7.95 dB | −8.12 dB |
| Peak directivity | **8.51 dBi** | **6.56 dBi** |
| Integration cross-check | 8.51 dBi | 6.55 dBi |
| Final solver energy | −35.05 dB at 24,681 steps (run stopped at 25,000) | −41.08 dB at 15,690 steps |

**The 5.8 GHz lobe is a design risk, not a success.** At the bore axis the
patch is about 10.5 dB below its own peak, and the peak sits 48° off the
inward axis. This is an isolated-tile, ideal-conductor result, but it means the
current 13 mm patch does not present a broadside pattern to the target. It has
not been explained by a converged mesh or by the omitted housing, neighbours
or target. The 2.44 GHz result is broadside but still underconverged relative
to the requested −40 dB energy criterion, so it is preliminary.

Files: [full report and model](../../results/a16_pattern/README.md) ·
[metrics](../../results/a16_pattern/metrics.json) ·
[low pattern CSV](../../results/a16_pattern/low.csv) ·
[high pattern CSV](../../results/a16_pattern/high.csv) ·
[geometry and logs](../../results/a16_pattern) ·
[plotter](../../em/hex60/plot_a16_pattern.py).

## 3. Tomography evidence at 16 × 8 and 32 × 8

These are model studies, not reconstructions from native full-wave data. The
fast 16 × 8/32 × 8 sweeps interpolate the isolated H patterns above, rotate them
for V, add path loss/phase and use a 2 mm tissue label map. They omit strong
multiple scattering, refraction, element mutual coupling, housing, switch and
phase drift. The nonlinear and bone tests use scalar 3-D Green-function
operators, not vector Maxwell solutions.

![A16 updated 16 × 8 interlayer Born-TV benchmark](../../renders/a16_16x8_3d_interlayer.png)

### Interlayer readings

The updated 16 × 8 array has 128 devices, 181.42 mm PCB radius, 55.772 mm row
pitch and alternating 11.25° rotation. Adjacent rows carry most of the useful
inter-layer scattered energy. Reading pairs at the largest row separations
adds little, and the full all-pair 3-D score is essentially the adjacent-row
score. The direct path remains tens of dB above the modelled scatter: at
2.44 GHz the direct RMS is about −65 to −75 dB and the scatter RMS about −105
to −107 dB, giving scatter-to-direct ratios of about −41 dB for
same/adjacent rows, rising to about −30 dB at seven-row separation. At
5.80 GHz the ratio runs from about −34 to −21 dB. The reconstruction above
uses a synthetic 20 dB SNR and 0.5°/0.5 % calibration error, so it is an
algorithm benchmark rather than an imaging prediction.

### Forearm and bone controls

| 16 × 8 test | Whole-cylinder r | Interior r | Evidence |
|---|---:|---:|---|
| Transmission (ray/loss model) | .739 at 2.4 GHz, .713 at 5.8 GHz; .734 pooled | .227 | Outline is strong; interiors are weak |
| Linear phase + magnitude | .851 | .409 | Improves the interior but not to a bone-specific level |
| Nonlinear joint fit | .848 | .424 | Two inclusions about 28 mm apart; no reliable two-bone pair |
| Fitted drift + 64 averages | — | .232 pooled transmission | Averaging did not recover the interior |
| Larger 32 × 8 ray fit | .842 | .393 | More paths did not improve the interior over the 16 × 8 result |

The 32 × 8 layout uses a front radius of 328.51 mm and an active-board
diameter of about 689.77 mm. It improved the free-space two-point split only
from 57 to 55 mm at 2.44 GHz and from 28 to 24 mm at 5.8 GHz; it did not
improve torso/forearm interior recovery. At 5.8 GHz, only **12 of 7,790**
qualified torso chords longer than 100 mm through tissue rose above three times
the synthetic noise; the 2.4 GHz count was 3,052. The 5.8 GHz torso interior
correlation was −0.092, versus 0.403 at 2.4 GHz. The new 5.8 GHz off-axis lobe
is a plausible contributor, but it has not been isolated by a controlled
comparison.

The bone controls are deliberately demanding: at a 0.10 contrast threshold the
joint solver matched 12 of 38 individual sites but **zero complete pairs**;
at 0.06 it matched seven complete pairs with zero control pairs, and at 0.04
eight pairs with two unrelated control pairs. One phantom and paired nulls are
not enough to claim repeatability. Multi-node illumination with 2, 4 or 8 TX
did not improve interior r over the repeat sequential scan (.442 versus .438,
.432 and .430), and about 31 % of low-band and 24 % of high-band usable 4-TX
samples fell more than 6 dB below the incoherent prediction. Counter-sweeping
2 µs chirps can separate smooth channels in the model (rank 12 of 12) but are
direct-path dominated; no bone reconstruction follows from them.

![A16 16 × 8 synthetic forearm slices and correlation values](../../results/tomography/a16_arm/forearm.png)

![Free-space two-point lateral response for 16 × 8 and 32 × 8](../../results/tomography/focus32/resolution.png)

Read [the forearm report](../../results/tomography/a16_arm/README.md), [the
bone/nonlinear report](../../results/tomography/a16_bones/README.md) and [the
array comparison](../../results/tomography/focus32/README.md) for the full
tables, thresholds and reproduction commands. Bulk arrays and the large
interactive viewers are regenerable local artifacts and are not tracked.

### Native chest32: one of 256 transmitters

The completed native run uses a 32 × 8 torso at 2.4 GHz with an ideal H field
box at device 128. The low-band torso and empty-bore runs converged at 616 and
632 steps (worst final energy about −34.5 and −35.8 dB). At 2.44 GHz the
relative complex field change over 255 receivers was **0.3067**; the median
loaded-minus-empty difference was about −12.2 dB, and the field opposite the
source was about 9.3 dB weaker with the torso. The torso mesh is 3.07 million
cells.

![Native one-transmitter receiver fields and loaded-minus-empty response](../../results/tomography/focus32/openems32/receivers.png)

The high-band sample is **not a field result**: openEMS cut its 496-step
excitation to the 256-step limit, the last logged energy was near −6 dB at
step 248, and no empty reference exists. It is retained as a timing datum
only. The source is an ideal field box rather than the A16 tile/PCB, and only
one transmitter column exists, so this does not validate the antenna pattern
or replace the sweep.

Files: [native report](../../results/tomography/focus32/openems32/README.md) ·
[summary](../../results/tomography/focus32/openems32/summary.json) ·
[check](../../em/torso32/check_native.py).

## 4. 64 × 32 full-body estimate

This section is a **planning calculation**. No 64 × 32 mesh, data set,
reconstruction or hardware design was run. The geometry applies the working
A16 pitch, inward reach and 13.6 mm housing depth to 64 positions per ring and
32 rows.

| Quantity | 64 × 32 estimate |
|---|---:|
| Nodes / H+V ports | **2,048 / 4,096** |
| Ring pitch / row pitch | 64.4 mm / 55.772 mm |
| Front clear diameter | **1,312.473 mm** |
| Module-centre diameter | **1,345.213 mm** |
| Outer housing diameter | **1,372.413 mm** |
| Row-centre span / outer envelope height | 1,728.933 mm / **1,803.296 mm** |
| Ordered cross-node links per tone (four H/V paths) | **16,769,024** |
| Reciprocal links per tone | 8,384,512 |

The height is the outer envelope including the half-module caps. A 1.80 m body
is therefore at the array's edge; the illustrative mannequin is scaled to
1.73 m. A larger axial margin would need more than 32 rows or a taller housing.

### Data volume and acquisition

The synthetic sweep currently samples 12 complex tones (5 low, 7 high). The
table compares that with one full 81-tone band and both 162-tone bands. The
four paths are HH, HV, VH and VV; the reciprocal model stores only one member
of each conjugate pair.

| Scheme | Ordered complex readings | Ordered complex64 | Reciprocal complex64 | Three synthetic arrays (ordered / reciprocal) |
|---|---:|---:|---:|---:|
| 12 tones (5 low + 7 high) | 201,228,288 | 1.610 GB | 0.805 GB | 4.829 / 2.415 GB |
| 81 tones, one band | 1,358,290,944 | 10.866 GB | 5.433 GB | 32.599 / 16.299 GB |
| 162 tones, both bands | 2,716,581,888 | 21.733 GB | 10.866 GB | 65.198 / 32.599 GB |

Scan slots are `4 × nodes × channels`: 98,304 for the 12-tone suite and
1,327,104 for 162 tones. At 500–100 slots/s the optimistic slot-only time is
**3.28–16.38 min** for 12 tones and **44.24–221.18 min** for 162 tones. These
figures exclude retuning, calibration, communications, phase reference,
receiver switching and subject motion. They are not a demonstrated scan rate.

### Fast forward model

The current local 32 × 8 12-tone sweep takes 0.8997 s for the torso and
1.7927 s for the 32 × 8 arm. Scaling by N² to 2,048 nodes gives:

| Scene | Current nodes | Estimated 64 × 32 nodes | Estimated time |
|---|---:|---:|---:|
| Torso | 256 | 2,048 | **57.6 s** |
| Arm (32 × 8 baseline) | 256 | 2,048 | 114.7 s |
| Arm (16 × 8 baseline) | 128 | 2,048 | 136.7 s |

This is code scaling on the same 8 GB M3 host, not a demonstrated memory fit.
The N² approximation neglects the N−1 factor; the exact ordered 12-tone
count is 0.34 % larger than the scaled estimate. The three 12-tone arrays alone
would total 4.83 GB before path generation and intermediate copies, so this
cannot be assumed to fit in 8 GB. The experiment was not run.

### Native FDTD scaling

The working 32 × 8 low-band torso mesh has 3,069,495 cells. Holding margins
constant and enlarging to the 64 × 32 ring/height gives about **25.4 million
cells** (8.28×); the high-band timing geometry would grow to about **156
million cells** (10.09×). Multiplying the measured low-band per-cell costs
gives about **36.49 min per transmitter** for torso plus empty reference and
**1,245.5 h ≈ 51.9 days** for 2,048 H-only transmitter pairs. This is a
planning extrapolation, not a run.

For the high band, the existing 256-step geometry is not a valid pulse. The
minimum valid full-pulse plus decay estimate is 1,488 steps, giving about
**2.97 h for one torso** even as a cell-scaled lower bound. Repeating that for
all 2,048 transmitters would be thousands of hours; the high-band timing basis
is invalid, so no completed high-band native full-body estimate is claimed.

### Rendering and volume

For an ellipsoidal **600 × 360 × 1,800 mm** body approximation (no arms), a
10 mm grid has **303,537** body voxels (about 1.2 MB float32); a 5 mm grid has
**2,442,165** voxels (about 9.8 MB). A 0.3 M-voxel volume is cheap to display.
The hard cost is producing trustworthy complex fields and inverting them. A
full generator with 27 bodies per node would contain about **55,296** bodies.

The illustrative Blender scene places 2,048 simplified modules around a
1.73 m mannequin, with a front sector hidden only for visibility. Its raw
1600 × 2000 render took **57.2 s internal / 60 s wall** at 64 Cycles samples
on the local Apple M3 Metal GPU. That timing covers Blender rendering only,
not FDTD, inversion or a real scan. The labelled poster is 1600 × 2624.

![64 × 32 geometry drawing: plan and front elevation](../../renders/sawaiz_fullbody_64x32_geometry.png)

![Illustrative 64 × 32 full-body concept poster](../../renders/sawaiz_fullbody_64x32_concept.png)

The poster is explicitly labelled **Illustrative geometry concept — not a
simulated or reconstructed scan**. Each node is simplified; the detailed PCB,
second passive ring, switches and electronics are not in the render.

Files: [folder notes](../../results/fullbody_64x32/README.md) ·
[estimate JSON](../../results/fullbody_64x32/summary.json) ·
[estimator](../../sawaiz_fullbody_estimate.py) ·
[drawing](../../renders/sawaiz_fullbody_64x32_geometry.png) ·
[concept render](../../renders/sawaiz_fullbody_64x32_concept.png) ·
[Blender scene](../../blender/sawaiz_fullbody_renders.py) ·
[poster captioner](../../blender/caption_fullbody.py) ·
[checks](../../checks_sawaiz_fullbody.py).

## 5. What this changes for the next build

1. **Do not freeze the second ring until the standalone and combined patterns
   are validated.** The ideal coupled-resonator estimate put it at 8.1 mm and
   the CAD now does so. The only new full-wave tile run gives a promising
   broadside 2.44 GHz pattern, but the low-band energy is preliminary, the
   housing/neighbours are omitted and the driven match is not evaluated.
2. **Fix or explain the 5.8 GHz 48° lobe before treating high-band imaging as
   credible.** The current patch points away from the target axis. Any
   reconstruction score that uses this pattern inherits that risk.
3. **The 16 × 8 and 32 × 8 models recover outlines, not reliable interior
   detail.** More transmitters, larger rings, extra rows, multi-TX and chirps
   did not overcome the synthetic interior/bone problem. The native chest32
   run is one low-band transmitter; it is not a native imaging data set.
4. **Keep the 64 × 32 plan as an architecture estimate.** At 2,048 nodes the
   12-tone ordered data are 1.61 GB per array, full sampling of both bands is
   21.7 GB, native low-band FDTD extrapolates to weeks, and the outer
   envelope is 1.37 m × 1.80 m. Reducing the native solve (for example coded
   illumination or a validated fast forward model) has to be justified
   separately; a 64 × 32 full-wave sweep is not the next bench step.

Related: [A16 selected unit](A16-ideal-c5-unit.md) ·
[A13 60 mm study](A13-60mm-concentric-tile-study.md) ·
[A15 calibration plan](A15-sequential-calibration.md) ·
[A18 C3 IQ firmware](A18-c3-iq-alignment-firmware.md) ·
[native chest32 report](../../results/tomography/focus32/openems32/README.md) ·
[arm report](../../results/tomography/a16_arm/README.md) ·
[bone report](../../results/tomography/a16_bones/README.md).
