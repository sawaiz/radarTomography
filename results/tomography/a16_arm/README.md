# A16 · 16 × 8 synthetic forearm

The local build writes **explore.html** for rotatable threshold surfaces and matching axial slices; regenerate it with `python -m tomography.a16_arm_view`. It is not tracked. Use **forearm.png** and **comparison.png** for the static figures. The surface threshold is a display choice. A 10 mm sampling interval does not establish 10 mm resolving power.

The large RF archives `rf.npz` (42 MB) and `shadow_rf.npz` (6 MB) are local
regeneration artifacts and are not tracked. The smaller reconstruction
archives `volumes.npz`, `calibrated.npz` and `shadow.npz` are retained. Run
`python -m tomography.a16_arm` to rebuild all of them.

## Review of the prior run

The stagger, radial position and pitch in tomography/run_a16_3d_interlayer.py agree with cad/sawaiz_c5_60_desktop.py. The 1,920 same-row plus 14,336 different-row ordered links exclude self-readings. Their reciprocal partners provide repeated observations in the ideal static model. The earlier 0.991 high-band correlation belongs to a weak artificial object with the same scalar operator and grid on both sides. The earlier solver applied calibration error to scatter after isolating it. Its direct-field table did not inject residual direct energy into the inversion. That benchmark cannot predict internal arm detail. The earlier low-band adjacent-row result was already slightly better than all rows. Counting additional pairs alone is insufficient.

## Simulated acquisition

The array has 128 devices, 181.42 mm PCB radius, 55.77 mm row pitch and alternating 11.25° rotation. Each transmits sequentially. The model samples 5 evenly spaced tones from 2.400–2.480 GHz and 7 from 5.725–5.875 GHz. HH means H transmit and H receive, HV means H transmit and V receive. The four combinations give 780,288 ordered complex observations. These are hypothetical coherent samples with a stationary object. The tone set does not establish radio support or phase reproducibility.

The existing isolated H patterns in results/a16_pattern are interpolated as field magnitudes and held constant within each band. V uses a 90° rotation. Projected transverse feed vectors give the polarization dot product on each path. This omits measured Jones patterns, angular phase, cross-polar leakage, housing, embedded coupling, switching transients, oscillator wander and motion. The previous low-band pattern stopped short of its energy criterion. This run uses no new openEMS solves and does not separate the contributions of the two ring carriers.

An offset, tapered 250 mm synthetic forearm has a nominal 2 mm skin, 5 mm fat layer, muscle and two tilted cortical inclusions. The coarse 4 mm forward quadrature undersamples thin layers and electrically short tissue wavelengths. Tissue path lengths use a separate 2 mm label map and 48 midpoint samples per bounded ray. The 10 mm inverse grid contains 6,107 points in a radius 80 mm, 300 mm long search cylinder. Truth labels are used for synthetic data generation and scoring only. The low-band tissue values come from [the project IT’IS table](../../../tomography/body.py). The high-band skin, fat and muscle values follow [PIER C 127, Table 2](https://www.jpier.org/ac_api/preview.php?id=22101401&t=ab#page=7). High-band cortical bone is an assumed relative permittivity of 10 and conductivity of 1.1 S/m. The fat parameters in the two sources differ substantially. Treat these as sensitivity assumptions, not matched tissue measurements.

## What each test measures

1. **Weak control** integrates a generic positive density (skin 0.72, fat 0.18, muscle 1, bone 0.21) using vector-projected spherical Green functions. Scale is deliberately set per tone to −30 dB scatter relative to full empty-link RMS. This is an optimistic algorithm test.
2. **Lossy scatter** replaces density with complex relative dielectric contrast normalized to muscle, with phase and loss on both voxel paths using the complex refractive index. It keeps the weak-control scaling and an unchanged direct path to isolate the scatter problem. This is a stress case. It does not solve Maxwell boundary conditions. The resulting roughly −61 and −64 dB ratios are model outputs under arbitrary normalization, not predictions of received power. The bone perturbation holds paths fixed and only changes local scattering contrast. It cannot establish bone detectability.
3. **Transmission** separately adds complex attenuation and phase to the direct term. Five parallel chords at 0 and ±6 mm along two transverse axes approximate a narrow bundle. The inverse uses a single straight path per pair and a different grid, clips log magnitude changes, discards links with empty magnitude under ten times the assumed noise RMS and uses 45 nonnegative iterations with light smoothing. There is no diffraction, refraction, surface reflection or realistic beam spreading. This deliberately favorable shadow model tests geometry and may significantly overestimate real outline recovery. The inverse estimates an attenuation proxy. It cannot identify tissue types.

The reference is an ideal empty scan. Multiplicative errors are independent per TX and RX port and tone with 0.5% amplitude and 0.5° phase standard deviations. Complex noise RMS is −50 dB relative to the full empty matrix, fixed across the stress and control per tone. The seed is 814. For scatter, subtract the empty scan and use six iterations of real CGLS with a free-space vector-projected operator. Each tone has unit data norm, the operator is normalized on a filled search cylinder, and each band gets equal total weight in fusion. Negative estimates are clipped at the end. The calibration experiment fits separable TX/RX gains against the empty template over only the selected links. It can remove some actual object signal. The 64-average case scales the same synthetic receiver noise by 1/8 with fixed drift. Clean uses the lossy scatter with no drift or noise. There is one phantom and one noise realization. Small score differences are not evidence of a repeatable advantage.

## Results

All rows and all four polarization pairs are used below. Pearson r compares reconstructed intensity to the generic density over the whole cylinder, including background.

| Test | 2.4 GHz | 5.8 GHz | Equal-band scatter fusion or pooled transmission |
|---|---:|---:|---:|
| Weak control | .820 | .888 | .879 |
| Lossy scatter, subtraction | .149 | .035 | .084 |
| Lossy scatter, fitted drift | .355 | .172 | .228 |
| Fitted drift and 64 averages | .374 | .186 | .232 |
| Clean lossy scatter | .371 | .186 | .235 |
| Transmission | .739 | .713 | .734 |

For pooled transmission, same rows score .493, same plus adjacent .713, different rows only .737, all .734. The all-row outline AUC is .988 but correlation only inside the arm is .227. Mean intensity at the bone labels exceeds the muscle mean by about 4% despite the opposite ordering in the phantom. The two bones are not recovered. AUC measures ranking of inside versus outside voxels, not boundary accuracy. A high whole-volume score can primarily reflect background rejection.

For an initial bench experiment, collect empty and loaded sweeps on a static, nonhuman phantom, repeat empty sweeps to quantify subtraction drift and measure the actual H/V patterns. Prioritize neighboring rows, retain separated rows for validation and log both transmission magnitude and complex residual. Compare bare patch, one ring and two rings using measured or separately solved patterns before attributing the 5.8 GHz outcome to a specific piece of copper.

## Files and reproduction

- rf.npz contains frequencies in GHz, nodes in mm, row IDs, ideal empty, loaded control and lossy IQ, clean scattered fields, fixed-path bone delta and receiver noise. shadow_rf.npz contains the transmission-loaded IQ using the same empty reference. Arrays are indexed by tone, TX port, RX port. H ports come first, then V. Same-device entries are zero placeholders.
- volumes.npz, calibrated.npz and shadow.npz contain reconstructed arrays in x,y,z order. volumes.npz also holds truth, labels, xyz and roi. L, H and B mean low, high and both bands. co combines HH and VV, quad combines all four. near includes same and adjacent rows.
- scores.csv, calibration.csv and shadow.csv list all 108 comparisons. inside_r excludes air. bone_dip is one minus mean bone intensity divided by mean muscle intensity. links.csv reports dB relative to each link group's empty RMS. Same-row cross-polarized direct terms vanish in the ideal projection, so those dB ratios are undefined.

Run from repository root with NumPy, SciPy, Matplotlib and Plotly installed and the existing pattern CSVs present.

```sh
python -m tomography.a16_arm
python -m tomography.a16_arm_inverse
python -m tomography.a16_arm_cal
python -m tomography.a16_arm_shadow
python -m tomography.a16_arm_view
python -m tomography.check_a16_arm
```
