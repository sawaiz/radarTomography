# Tests and reproduction

Commands start at the repository root. The completed P0 studies used Python 3.13 on Windows with openEMS v0.0.36-93-g7b9cd51 and CSXCAD v0.6.3-48-gcec39c1. The report and archive checks also ran on macOS. NumPy, SciPy, Matplotlib and h5py are in [requirements.txt](../../requirements.txt). Install the matching [openEMS Python bindings](https://docs.openems.de/en/latest/python/openEMS/Tutorials/Simple_Patch_Antenna.html) separately for electromagnetic simulation.

## Fast checks

| Command | What it verifies |
|---|---|
| `python channels.py check` | Reconstructs all 12 arrays for each archived geometry in memory and checks SHA-256 digests of the original C-order data |
| `python channels.py restore` | Same check and writes missing results/c3_32.npz and results/c3_32_800.npz |
| `python checks.py` | Explicit versus factored scalar channels, saved Gram matrices, port normalization and feedback through mismatched loads |
| `python sawaiz_analysis.py` | Recomputes the SAWAIZ one-ring geometry, 81-tone horizontal PSF, timing/data budgets and cost snapshot |
| `python checks_sawaiz.py` | Checks the SAWAIZ summary, 64-node/1-ring geometry, $6.588/$421.632 cost arithmetic, CAD bodies and rendered artefacts |
| `python sawaiz_c5_analysis.py` | Recomputes the C5 16-node desktop geometry, 2.4/5.8 GHz scalar PSFs, 5.8 GHz patch size, timing/data and cost |
| `python checks_sawaiz_c5.py` | Checks the historical A12 56/60 compact summary, ANT_2G/ANT_5G pin map, 5.8 GHz patch/CAD bodies, costs and renders |
| `python sawaiz_60mm_study.py` | Recomputes the 60 mm reference tile's ring modes, patch resonances, coil clearances/areas, board impact and cost range |
| `python checks_sawaiz_60mm_study.py` | Checks the corrected 60 mm study: turn pitch, 0.64 mm TX/RX gap, ring n=2 caveat, annulus and cost planning |
| `python sawaiz_ideal_design.py` | Recomputes A16's annular modes, suspended-stack permittivity, two-pole bandwidths, coil SNR/power FOMs, size trade and cost |
| `python checks_sawaiz_ideal_design.py` | Checks A16's ring mode/feed rank, 5 mm air stack, openEMS pole, matched bandwidth, coils, size/trace trade, cost and figure |
| `python openems_validation_figures.py` | Renders the raw openEMS ring S11/impedance/coupling and 5.8 GHz patch mesh-sensitivity figures used in the README and A16 |
| `python cad/sawaiz_c5_60_desktop.py detail` / `ring` | Builds the selected A16 60/64 module and 16-node ring SolidCraft files |
| `python checks_sawaiz_c5_60.py` | Checks the selected A16 CAD parameters, module bodies, ring pattern, carriers/coils, renders and geometry links |
| `python checks_ringlab_update.py` | Checks the 27 December RingLab archive digest, unchanged phase-kit files, A17 capability caveats and documentation links |
| `python checks_c3_iq_align.py` | Compiles the C3 IQ estimator/command host tests, exercises the serial capture client with a fake port, checks patch provenance and validates the C3 clock/phase simulation results |
| `python interferometry.py` | Phase slope, simultaneous pilot cancellation and two-tone power mixing |
| `python report.py` | Checks channel indices, complex subtraction, normalization, saved empty/loaded grids and pulse timestamps, then rebuilds figures |
| `python drawings.py` | Recreates the dimensioned drawing from the saved geometry |
| `python RingLab/schedule_check.py` | Verifies both historical switched VNA schedules |
| `python RingLab/hardware/VNA32/calibration.py` | Exercises synthetic demodulation, one-port calibration and through correction |

The [channel archive](../../results/archive/) stores 27 frequencies per file. The direct wave is dictionary encoded by its exact complex bit pattern. Only one triangle of the reciprocal scattered wave is needed. The loaded wave and power waves follow algebraically. The separate early eight-board example is [c3_8.npz](../../results/c3_8.npz). Large reconstructed files are ignored by Git.

## Numerical studies

These commands regenerate outputs under results. Back up any local experimental data first. Use one BLAS thread for the many small matrix products if the default is slow.

- `python quick.py` sweeps board count, diameter and pitch. The nominal 609.19 mm pose and eight-board example predate the final 800 mm choice.
- `python aperture.py` runs the 800 mm aperture study. It evaluates all tones for the center and 2.442 GHz for off-center heights.
- `python vector.py` and `python radius.py` use the free-space vector propagator with geometric spreading and two polarizations at 2.442 GHz.
- `python RingLab/experiment.py` reproduces the older VNA32 examples. The legacy signals.py uses targets.json and the historical single-feed detector schedule.

## Full-wave studies

The [P0 run folders](../../em/) contain geometry.xml, the setup, staggered current and voltage probes, solver statistics and normalized data. [Logs](../../logs/) document decay. For instance, a standalone P0 board test is `python dual.py board build/trial --diameter 32 --tx 3`. Always use a new output directory. The [port convention](https://docs.openems.de/en/latest/python/openEMS/ports.html) is outgoing voltage divided by incident voltage at the excited port, all others terminated in 50 Ω.

Start with [the equation screens](../screening.md). Run `python screen.py`, `python shortlist.py` and `python cad/check.py` from the root. The last command checks the prototype mask differences, antenna coordinates and SolidCraft parameters. Use the saved openEMS files for comparison before spending more compute.

The following is the historical exhaustive workflow. The original campaign.py prints the initial study plan. The revised optimize.py uses a shared grid for the feed sweep. Run `python qualify.py` in a clean checkout with em/jlc available to perform the entire revised study. It resumes existing completed columns under study. If changing inputs, give prior runs a separate folder so they are not reused. The first stage reuses the saved reference and varies lateral spacing, substrate cells, box size, air resolution and stopping threshold. The next stages rank full-band worst reflection, refine local candidates, evaluate a separate grid, and measure all eight board columns. Each openEMS process uses two threads. The default pool runs four independent jobs. Budget hours on Chimera.

## Hardware checks

Use a working copy. A direct rebuild replaces board files. The generator relies on the default macOS KiCad 10 footprint libraries. Compile the small routing helper and use KiCad's bundled Python.

```sh
clang++ -O3 -std=c++20 cad/routes.cpp -o cad/routes
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 cad/board.py active
kicad-cli pcb drc --refill-zones --exit-code-violations -o cad/refill.txt cad/C3-active.kicad_pcb
```

Check for zero violations and zero unconnected pads, then verify the offset drill locations against the drawing and SolidCraft model. CAD clearance checks cannot certify RF performance. The route generator handles low-speed and power nets automatically. Inspect them by hand before fabrication. Generator output can differ in UUIDs from the committed board.
