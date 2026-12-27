# A5 — synthetic one-layer test pattern, Born data and TV reconstruction

Status: **completed numerical testbed; not a full-wave or hardware measurement.** The requested first experiment was generated and reconstructed with the choices below.

> **Geometry note:** this completed test uses the historical **A1b 48-node layer**. The selected SAWAIZ prototype is now a C5 16-node desktop ring with a 5.8 GHz patch and magnetic front end; the C3 64-node one-ring is the scale-up; see [A12](A12-c5-desktop.md) and [A11](A11-sawaiz-prototype.md). The 48-node Born result is not a SAWAIZ geometry result.

> **Frequency-plan note:** the 81-tone, 1 MHz-spaced grid below is a synthetic ideal. ESPARGOS native WiFi CSI is channelised (20/40 MHz, 56/114 tones) and retuning requires re-calibration; stepwise frequency switching is possible but a seamless coherent 1 MHz sweep is not a native mode. See [A7](A7-frequency-sweep.md).

- Geometry: **one A1b layer**, 48 nodes on the module-centre ring radius 457.7116 mm, 2.400–2.480 GHz in 1 MHz steps (81 tones).
- Forward model: **2-D scalar Born scattering** with ideal and noisy datasets.
- Phantom: an irregular multi-lobe shape with varying density, three dense inclusions and one low-density inclusion.
- Acquisition: **all 48 × 47 = 2,256 ordered TX/RX pairs at all 81 tones**; loaded-object and empty-reference fields.
- Reconstruction: **Born inversion with an isotropic total-variation prior** (TV), solved as a bounded real-density problem.

![A1b one-layer phantom and 48-node ring](../../results/tomography/a1b_2d/phantom_geometry.png)

## Forward model and data

The background is homogeneous. A unit line source at transmitter `j` produces the incident field

`u_j(r_m) = G(r_m, r_j)`, with `G(r, r') = (1 / 4i) H0^(1)(k |r - r'|)` in 2-D.

The Born scattered field from a density `x_m` in pixel `m` is

`d_f(tx, rx) = alpha * k_f^2 * dA * sum_m G(r_rx, r_m) G(r_tx, r_m) x_m`

where `alpha = 0.15` is the relative-permittivity contrast per unit density and `dA` is the pixel area. The empty-ring field is the direct Green function at each receiver; self-channels are zero and excluded. The data arrays use axes `[frequency, TX, RX]`.

The truth is evaluated on a **2.5 mm** grid (160 × 160, 20,108 pixels inside the 200 mm target radius). The inverse uses a **5 mm** grid (80 × 80, 5,024 unknowns). This is deliberate: the reconstruction does not solve the identical fine discretisation used to make the data.

| Item | Value |
|---|---:|
| Ring radius (module centres) | 457.7116 mm |
| Nodes / node spacing angle | 48 / 7.5° |
| Frequencies | 81, 2.400–2.480 GHz |
| Ordered pairs per tone | 2,256 |
| Complex samples per ideal or noisy dataset | 182,736 |
| Truth grid | 2.5 mm, 160 × 160, 20,108 in-target pixels |
| Inverse grid | 5 mm, 80 × 80, 5,024 unknowns |
| Target / phantom outer limit | 200 mm radius / 195 mm |
| Contrast per density | 0.15 |
| Max relative permittivity contrast | 0.1338 (density peak 0.8918) |

### Phantom

The phantom is seed `42` (`tomography/phantom.py`): a star-shaped boundary with 3-, 5-, 2- and 7-fold harmonics, radius 150 mm times a bounded modulation; density varies smoothly through the shape with seeded phase terms, then four Gaussian inclusions (three dense, one rarefied). The density range inside the phantom is **0.03–0.8918**, with mean **0.4792**. The support is about 2,930 coarse pixels (11,465 fine pixels), inside the central 400 mm diameter region. See the [phantom metadata](../../results/tomography/a1b_2d/summary.json) for the exact harmonic/inclusion parameters.

### Noise and calibration

- Ideal: no noise, no calibration error.
- Noisy: complex Gaussian noise on the **scattered** field at **20 dB SNR** relative to the RMS scattered field (`sigma = 6.35e-4` versus scattered RMS `6.35e-3`).
- Noisy calibration: static per-port per-frequency amplitude errors with standard deviation **0.5 %** and phase errors with standard deviation **0.5°**, applied to both the empty and loaded fields. The empty reference shares these calibration errors but has no receiver-noise draw; the noisy loaded field adds the complex noise to the scattered term.
- Noise seeds: receiver noise 20261228; calibration 20261229.

The six saved field arrays are `empty_ideal`, `loaded_ideal`, `empty_noisy`, `loaded_noisy`, `scatter_ideal`, `scatter_noisy`, plus the noise and calibration factors. The loaded/empty identity and reciprocity hold to numerical precision in the [validation script](../../tomography/check.py).

![All-channel synthetic data views](../../results/tomography/a1b_2d/channel_data.png)

## Reconstruction

The inverse minimises

`0.5 / N_data * ||H x - d||_2^2 + lambda * TV_mean(x)`

over `0 <= x <= 1`, where `TV_mean` is the mean isotropic TV with a small smoothing `delta = 0.02` and `H` is the same 2-D Born model evaluated on the 5 mm grid. `H` maps real density to complex fields, so its real adjoint supplies the gradient. `L-BFGS-B` converged in 14 iterations for both cases. The chosen weights are `lambda_ideal = lambda_noisy = 1e-6`; these were selected from a small sweep on the seeded phantom and are not a universal choice.

![Ideal and noisy reconstructions, truth and error maps](../../results/tomography/a1b_2d/reconstruction_comparison.png)

| Metric | Ideal reconstruction | Noisy reconstruction |
|---|---:|---:|
| NRMSE over the 200 mm disk | **10.31 %** | **10.31 %** |
| Pearson correlation | **0.9892** | **0.9891** |
| MAE (density) | 0.0206 | 0.0205 |
| Support IoU at x > 0.05 | **0.9334** | **0.9334** |
| Support IoU at x > 0.10 | **0.9544** | **0.9534** |
| Reconstructed peak (truth 0.8900) | 0.8538 | 0.8524 |
| Mass relative error | +0.113 % | +0.092 % |
| Relative data residual | 0.499 % | 10.055 % |

The noisy and ideal reconstructions are nearly identical. At this 20 dB scattered-field SNR, 81 tones and 2,256 ordered channels per tone, the TV prior absorbs the added noise; the remaining ~10 % error is dominated by the **5 mm inverse grid versus 2.5 mm truth discretisation**, TV smoothing and the loss of sub-grid detail, not by the noise draw. This is a synthetic test result, not a claim about measured hardware noise.

The relative data residual follows the noise level: the ideal-data inversion reaches 0.499 % (from the coarse/fine model mismatch and TV), while the noisy inversion sits at 10.055 %, essentially the 20 dB noise floor. The recovery is slightly blurred at the outer boundary and slightly low at the densest inclusion, as the error maps show.

![Density line profiles, truth and reconstructions](../../results/tomography/a1b_2d/profiles.png)

## What was collected

The output directory is [results/tomography/a1b_2d](../../results/tomography/a1b_2d):

| File | Contents |
|---|---|
| [measurements.npz](../../results/tomography/a1b_2d/measurements.npz) | `frequencies_ghz` (81), `nodes_mm` (48×2), empty/loaded/scattered fields for ideal and noisy cases, shape `(81, 48, 48)` complex, axes `[frequency, TX, RX]`; noise and calibration arrays |
| [channels.csv](../../results/tomography/a1b_2d/channels.csv) | All 2,256 ordered TX/RX pairs with node indices, angles and coordinates |
| [frequencies.csv](../../results/tomography/a1b_2d/frequencies.csv) | The 81 tone frequencies |
| [phantom.npz](../../results/tomography/a1b_2d/phantom.npz) | Fine density/support/mask and coarse truth/support/mask |
| [reconstruction.npz](../../results/tomography/a1b_2d/reconstruction.npz) | Truth, ideal and noisy reconstructed density maps and masks |
| [summary.json](../../results/tomography/a1b_2d/summary.json) | Model settings, phantom parameters, noise/calibration settings, optimiser status, all metrics, runtime and file list |
| `phantom_geometry.png`, `channel_data.png`, `reconstruction_comparison.png`, `profiles.png` | Figures in this note |

## Limits and next tests

- This is **2-D scalar Born**, not a full-wave solution and not a measurement. Multiple scattering, housing, finite patch patterns, mutual coupling, multipath, material dispersion and 3-D propagation are absent.
- The density is modelled as a fixed real contrast scaling. Absorption, complex permittivity and frequency-dependent materials are not separated.
- The static calibration error is the same on empty and loaded fields; this is not a time-varying drift study. A real scanner needs reference/calibration acquisition and drift tracking.
- The inverse uses a 5 mm grid; finer features than that are intentionally lost. The 2.5 mm truth grid is already finer than the actual 2.4 GHz array PSF (~38–41 mm in the full A1b analysis).
- Only one layer (48 nodes) was used. Extending this to 23 layers/1,104 nodes requires a 3-D forward operator and a genuinely 3-D reconstruction; it is not implied by this 2-D result.
- Next useful synthetic experiments: noise/phase-drift sweeps, air/water or heterogeneous background tests, multi-layer 3-D, and comparison with measured coherent CSI/IQ from a bench ring.

## Reproduce

```sh
.venv/bin/python -m tomography.run_a1b_2d --out results/tomography/a1b_2d
.venv/bin/python -m tomography.check
```

The run takes about 31 s on the local Mac, dominated by the 81-tone exact Hankel evaluations on the 2.5 mm forward grid.
