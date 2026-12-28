# Array comparison and all-receiver scans

[Bone controls](controls.png) · [Two-point response](resolution.png) · [Chest slices](torso/chest.png) · [Native one-transmitter check](openems32/README.md)

The local build also writes self-contained interactive viewers `explore.html`
and `links/explore.html`. They embed the simulated arrays and are **not
tracked**; regenerate them with the `focus_report` and `focus_links_view`
commands below.

## Geometry and scan time

The 16 × 8 baseline uses 181.42 mm PCB radius. The large 32 × 8 layout uses a front radius of 64.4/(2 sin(π/32)) mm and 16.37 mm inward reach, about 657 mm clear diameter and 690 mm PCB-center diameter. Both have 55.77 mm axial pitch with a half-slot offset on odd rows. The 32-position same-radius diagnostic named dense overlaps mechanically and is excluded from design recommendations. The layouts are simulation coordinates only. No SolidCraft or KiCad design was modified.

The links directory contains arm16.npz, arm32.npz and torso32.npz. Read received, through or empty in [tone, TX device, TX H/V, RX device, RX H/V] order. H is index 0, V is 1. Device IDs increase around each row from 0. Diagonal device blocks are placeholders for inactive receivers. The data are complex phasors at five 2.400–2.480 GHz tones and seven 5.725–5.875 GHz tones. The fast model uses projected antenna patterns, material-dependent optical path and loss, independent TX/RX port drift and receiver noise. V uses a rotated H pattern estimate. Strong scattering, refraction and interactions between tiles are excluded from these transmission matrices. The two arm scalar archives are separate 2.4 GHz multiple-scattering estimates on a central slab. In those archives both feeds are scalar magnitude proxies and do not predict true polarization isolation.

The latest local arm64 rebuild (28 December 2026) produced 7,047,168 complex readings across all three cases in 6.91 s including imports, path generation, archive writes and numerical checks; the three link scenes took 4.80 s. Cached geometry took 2.27 s. The additional five-tone scalar arm calculations for both arrays took 2.11 s. These timings exclude reconstruction, the HTML export, generating the base phantoms, physical scan time and openEMS. The solver reuses propagation paths and matrix factorizations across all source columns. [Fresh timing](links/fresh.json) · [Cached timing](links/cached.json) · [Link statistics](links/bands.csv)

## What changed with 32 devices

The 3D ray comparison uses dual-polarization, reciprocal complex observations, attenuation and adjacent-frequency phase differences. The receiver noise floor is referenced to the previous 16-node ring with a √2 penalty on the large array to represent shorter per-port dwell. The inversion and dip detector use the earlier 5 × 5 × 10 mm reconstruction grid. Directly comparable whole-volume r / inside r and pair matches at the 0.10 threshold across 19 correlated slices are as follows.

| Case | Whole | Interior | Pair matches |
|---|---:|---:|---:|
| Prior 16 × 8 phase + magnitude | .851 | .409 | 2 |
| Prior 16 × 8 nonlinear single scatter | .848 | .424 | 0 |
| Current 16 × 8 ray fit | .850 | .405 | 2 |
| Current large 32 × 8 ray fit | .842 | .393 | 0 |

The ray fit omits the previous small additive scattered term. The larger ring has more paths but a smaller vertical viewing angle. The fully sampled [volume results](volume.csv) include a threshold sweep. Those scores cannot be directly compared with single-plane scores.

The ideal free-space point response uses the squared, normalized complex inner product of all off-diagonal V-link responses. Two equal, in-phase points along X are counted as separated when the center is at least 3 dB below peak and the maxima on either side are within 5 mm of the specified positions. At 2.44 GHz the first qualifying spacing was 57 mm on 16 × 8 and 55 mm on the large 32 × 8. At 5.8 GHz it was 28 and 24 mm. This is a criterion for this particular matched filter and coherent point pair. It is not a fundamental bound in tissue. [PSF results](psf.csv)

## Multiple scattering and focusing

The scalar 3D volume integral solver uses outgoing free-space Green functions, cell-integrated self terms and a direct dense solution for all incident fields. It includes repeated scattering within a truncated central segment. Forward samples are 4 mm apart over ±16 mm in z. The fit uses 5 mm sampling over ±15 mm, an effective muscle density, positivity and a smoothness penalty. The exterior estimate comes from the ray reconstruction. Eight initial sequential iterations and fourteen further iterations are fixed budgets. These are model comparisons, not converged vector electromagnetic solutions.

A sequential pass is followed by an equal number of additional shots at unit total TX power. On simultaneous shots the inactive half of the array receives. Flat-phase, phase-conjugated and complex amplitude/phase weights use a 7 × 7 target raster. Adaptive weights use estimated internal fields. Oracle weights in the focusing diagnostics use the actual synthetic fields only as an upper-reference test. At 2.44 GHz, phase-only steering reduced median distance to maximum power from 23.3 to 18.3 mm in the large array. Only 15% of specified spots peaked within 10 mm. [Pointing results](pointing.csv)

The chirp comparison splits active transmitters between opposing 2 µs sweeps, using five cardinal-spline samples and the exact design Gram matrix for compressed noisy IQ. Beam weights are fixed at the center frequency for inversion. The viewer separately illustrates steering recomputed per frequency, using interpolated fields and synthetic relative phase. The secondary thin-slab study compares 2.44 and 5.8 GHz on the same 2 mm grid and ±4 mm axial extent. Its results are sensitivity checks only. [Thin slab](thin_check.csv)

For the center slice, the detector smooths only in-plane and uses the previous 0.10 threshold and 10 mm matching radius. Single-tone phase focus produced two apparent matches in the original and bone-free large ring. Rotating the bones by 90° while leaving the rest of the arm unchanged produced zero correct matches. Adaptive counter-sweeps likewise gave two original matches, zero rotated matches and one false candidate in the control. At 3.2 mm forward spacing the large-ring scattered matrix differed from the 4 mm case by about 6% in relative norm. No reliable two-bone result follows from these simulations. [Detection controls](detections.csv) · [Mesh check](mesh.csv) · [Wave metrics](wave.csv)

## Torso

The synthetic chest extends the original torso geometry with axial variation. It contains 16 named tissue classes plus air. Some IT’IS materials share coefficients. The [dielectric table](torso/dielectrics.csv) records the per-frequency permittivity, effective conductivity and source row calculated from the [IT’IS Foundation table](https://itis.swiss/virtual-population/tissue-properties/database/dielectric-properties/) using the Gabriel four-pole model. This is a geometric phantom. No person was imaged.

The ray model samples a 2 mm material volume, then fits relative attenuation on a 10 mm grid. Below three times the synthetic noise RMS the inverse treats attenuation as a lower bound. The comparison interior retains skin, fat and air and replaces the other tissues with muscle. At least one usable reading above that threshold was present on 3,052 of 7,790 qualified chords longer than 100 mm through tissue at 2.4 GHz and 12 at 5.8 GHz. Higher overall than interior correlation indicates strong outline information and weak organ discrimination. A separate scalar 2D Helmholtz solve uses one 32-position transverse ring and an absorbing boundary to check focusing at both band centers. It is not an eight-row Maxwell inversion. [Torso metrics](torso/metrics.csv) · [Regional data](torso/regions.csv) · [Steering](torso/steering.csv)

## Reproduction

Run from the repository root using NumPy, SciPy and Matplotlib. Existing A16 element CSVs and reference archives are required. The checked output directory includes a derived IT'IS table so regenerating it does not require a connection.

Bulk arrays under this folder (`*.npz`, `links/*.npz`, `torso/*.npz`) and the
self-contained HTML viewers are regenerable local artifacts and are not
tracked. Static figures, CSV/JSON summaries, source and the small native
one-transmitter check are tracked. The commands below rebuild the arrays and
viewers.

```sh
python -m tomography.focus_array
python -m tomography.focus_wave
python -m tomography.focus_chirp
python -m tomography.focus_stress
python -m tomography.focus_limits
python -m tomography.focus_bandcheck
python -m tomography.focus_torso
python -m tomography.focus_thorax_wave
python -m tomography.focus_report
python -m tomography.focus_links --fresh --wave
python -m tomography.focus_links_view
```

## Chimera openEMS run

A separate 16 × 8 low-band system trial uses em/hex60/a16_arm_fdtd.py (run16.py on Chimera). Only device 64 H transmits. Node numbers start at zero. Ports interleave H and V. The grid is 217 × 217 × 293. PEC stair-step faces model the finite grounds, driven hex rings and passive hex rings with 50 Ω probe feeds. The simplified stack omits dielectric carriers, the 5.8 GHz center patch, feed routing and electronics. The time domain results are written under radarTomography/arm16_fdtd_v1 on Chimera. arm, empty and muscle scene commands are chained on success. Each column.npz is a single excited port across 81 low-band evaluation frequencies. An 8,000-step limit and −40 dB energy target are requested. Inspect the final logs and mesh convergence before using the difference between arm and muscle as evidence. No openEMS results enter the fast-solver scores above.

## Native chest32 one-transmitter benchmark

A separate 32 × 8 torso trial on Chimera (`chest32_native`) completed one low-band torso column, its empty reference and a high-band timing sample. The result and its model limits are in [the native report](openems32/README.md), with [the one-transmitter receiver figure](openems32/receivers.png) and [per-receiver readings](openems32/readings.csv).

The low-band run is converged: the torso reached about −34.5 dB at 616 steps and the empty bore about −35.8 dB at 632 steps, with 3.07 million FDTD cells. The relative complex field change over 255 receivers at 2.44 GHz was 0.3067. Its source is an ideal H-polarized field box, not the A16 tile/PCB, so this is not an antenna-pattern validation and it does not replace the pattern-and-ray sweep above. The high-band timing sample is **not usable for fields**: it was capped at 256 steps, truncated the excitation, ended near −6 dB and has no empty reference. Only one of 256 transmitter columns is present; the full native sweep is not complete.
