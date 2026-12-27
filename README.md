# RingLab · microwave tomography

**How much detail can a ring of inexpensive radios recover?** RingLab tests this on stationary bench targets. It combines a rotating choice of transmit and receive antennas with vertical travel, then focuses the complex measurements into an image. The first design goal is to distinguish two objects reliably across a useful volume.

[Design history](docs/history/README.md) · [Engineering drawings](docs/drawings/layout.svg) · [Measurement model](docs/history/P0.md) · [Interferometry](docs/interferometry.md) · [Tests](docs/tests/README.md)

![RingLab with inward-facing patches, two rails and rear electronics](cad/RingLab.png)

## P2 square antenna prototype

The selected prototype has **28.7 mm square patches, 7.6 mm orthogonal feed offsets and 68.8 mm pitch**. Both Chimera finalist runs finished. Across 2.400–2.480 GHz, the square achieved −7.01 dB worst S11 and −11.17 dB mean reflected power. The 33.3 mm disk on its finest grid achieved −4.99 dB worst S11 and −9.46 dB mean reflected power. Selection follows the requested worst-band objective.

![Completed finalist comparison](results/design/validation.png)

[Equation screening and bench procedure](docs/screening.md) · [Full comparison](results/design/validation.csv) · [Raw square result](study/square2/setup.json)

This selects the best tested candidate. The disk still shifts with mesh refinement, and the final square has one grid. A second square grid, full eight-port board, mask loading and bench validation remain pending. The 68.8 mm pitch and 50 mm width are retained. The historical P0 imaging studies below use 61.4 mm pitch.

## What the P0 simulations say

Moving the ring matters most for vertical detail. In the ideal sweep, translating through 600 mm narrowed the center point response vertically from 136 mm to 40 mm. Accounting for geometric spreading and dipole polarization gave a more conservative 50 mm estimate. The two-target test asks a harder question than imaging one point.

| Experiment at the center | Horizontal | Vertical |
|---|---:|---:|
| Fixed ring, 81 tones, point width at half power | 32.9 mm | 136.4 mm |
| Translated, 81 tones, point width at half power | 35.4 mm | 40.3 mm |
| Translated, 2.442 GHz, vector dipole point width | 34.1 mm | 50.2 mm |
| Translated, 81 tones, first passing separation of equal coherent points | 60 mm | 72 mm |

The last row requires a 3 dB valley below the weaker peak with both peak positions within 8 mm of the true points. The separation sweep advances in 2 mm steps. This is a noiseless, perfectly calibrated in-air reference. It tells us little about penetration in lossy materials. For a first bench test, use a 400 mm diameter by 400 mm tall central cylinder and compare repeated measurements against [axial](results/vector.csv) and [radial](results/radial.csv) predictions.

![P0 point profiles, two-target test, off-axis sensitivity and initial antenna trials](results/overview.png)

## Hardware

The ring holds 32 tangent boards at an 800 mm face diameter. Four square patches on each 50 × 250 mm PCB provide eight feeds at 68.8 mm vertical pitch. Each ESP32-C3FH4 connects to one feed at a time through a SKY13418-485LF. A centered rear USB-C connector exits through a side recess. The proposed JLCPCB four-layer 1.6 mm stack uses L3 as the patch return and keeps L2 clear under the patches.

| File | Purpose |
|---|---|
| [KiCad 10 board](cad/C3-active.kicad_pcb) and [project rules](cad/C3-active.kicad_pro) | Open together to inspect routing, planes, pads and constraints |
| [Exposed copper board](cad/C3-exposed.kicad_pcb) · [Rules](cad/C3-exposed.kicad_pro) · [Render](cad/exposed.png) · [DRC](cad/exposed.txt) | Matched comparison with the masked board above |
| [SolidCraft assembly](cad/RingLab.solidcraft) | Parametric board arrangement and rail geometry |
| [Front](cad/front.png) · [Rear](cad/rear.png) · [Pin map](cad/connections.csv) | Review component placement and connectivity |
| [DRC report](cad/refill.txt) | Geometric and connectivity checks on the assigned board nets |
| [Geometry parameters](cad/parameters.json) | Disk and probe dimensions used by the board generator and drawing |
| [P0 snapshot](https://github.com/sawaiz/radarTomography/tree/ringlab-p0) | Original active layout, model and first full-wave trials |

![Dimensioned board, orthogonal feed locations and top-view ring drawing](docs/drawings/layout.png)

**Prototype status.** KiCad DRC cannot check design intent. The board has no independent schematic or ERC. Verify RF launches, inactive switch loads, ground continuity, USB impedance and ESD, power integrity, crystal layout, thermal pads, via treatment, pin orientation and cable fit before ordering. The SolidCraft parts use simplified component envelopes. Fasteners, strain relief and the translation stage still need mechanical design.

Keep the common 3.3 V supply. The [C3 operating table](https://documentation.espressif.com/esp32-c3_datasheet_en.pdf#page=55) gives a 3.0 V minimum. The [switch](https://d1ehax0mqsd4rz.cloudfront.net/-/media/SkyWorks/Documents/Products/701-800/SKY13418_485LF_201712F.pdf?rev=bdd4e20cbea24a31ac4f11fe4ba4e5cf#page=4) accepts 3.3 V at its supply but specifies 1.35–2.70 V for a high input. Three 10 kΩ / 15 kΩ dividers target 1.98 V. Check their timing and noise margins on the bench.

## From a tone to an image

1. Excite one of 256 ports. Exclude all eight receive choices on that radio. This gives 63,488 ordered channels per frequency, or 31,744 reciprocal pairs with identical linear terminations.
2. Sweep 2.400–2.480 GHz in 1 MHz steps in simulation. The 81 tones, 31 translations and all directions give 159,418,368 complex samples. One explicit signal pose is archived for each major geometry. Scan profiles accumulate all contributions without storing a dense 31-pose signal cube.
3. Subtract the empty field from the loaded field after complex calibration. Apply conjugate propagation phases from each transmitter to a test point and back to each receiver. Sum coherently and plot squared magnitude. [Model assumptions and equations](docs/history/P0.md) describe the two-bead phantom and array indexing.
4. Test for phase drift, false peaks, motion sensitivity and clipping. The modeled bead signal is about 67 dB below the RMS direct field. Try a stronger reflector before attempting the dielectric phantom.

![Transmitted, received and background-subtracted simulated voltage](results/signals.png)

**Can frequency scanning help?** Yes, if phase survives switching and tuning. The [sweep and beat experiment](docs/interferometry.md) shows why a pilot is important and how path precision differs from target separation. [ESP-SDR](https://github.com/ESPARGOS/esp-sdr) documents receive capture. The coherent source and phase reference still need bench validation. A sample rate alone does not demonstrate a coherent sweep.

## Reproduce the results

Use Python 3.11 or newer. These commands restore both 32-board channel archives without requiring a field solver. They also verify every restored array against its original checksum.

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
python cad/check.py
python drawings.py
```

On Windows use the virtual environment's python.exe. The [test guide](docs/tests/README.md) covers regeneration, the openEMS campaigns, KiCad checks, and what counts as a pass. Numerical studies were run on Chimera. Machine-specific connection details are unnecessary to reproduce the scripts.

## What to build first

Start with two radios and a controlled cable or free-space path. Repeat after resets, channel changes and TX/RX swaps. If phase is repeatable, test eight nodes with a reference target and quantify the empty-scene residual over a full scan. Scale to 32 after the instrument predicts a held-out target. If phase fails, retain raw IQ and test power-only or differential imaging independently.

The [original reference package](RingLab/README.md), [updated handoff](ringlab_export/README.md) and [historical purchasing estimates](ringlab_export/purchasing.md) are preserved for context. Earlier passive VNA boards and their fabrication previews are separate from the active C3 design.

[Electronics review and JLC parts costs](docs/manufacturing/review.md) · [Board construction cost comparison](docs/manufacturing/construction.md). U2 now has a provisional local 3D body model. Independent electrical and manufacturing review remains pending.
