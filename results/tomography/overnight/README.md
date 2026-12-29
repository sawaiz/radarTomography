# Eight-level torso reconstruction

Chimera finished 384 of 384 openEMS cases. The ring has 32 sites per level, eight staggered levels about 55.8 mm apart and 64 active source sites distributed over all eight levels. Each source ran twice (tangential H and vertical V) in empty, torso and torso-plus-insert scenes. Each run recorded two field components at 255 other sites. The 13 frequencies from 2.400 to 2.480 GHz come from the same pulse and are correlated.

**The usable result is a relative RF attenuation volume.** Transmission tracks the broad torso region. Interior conductivity agreement is weak and the 30 mm sphere is misplaced. These data do not support organ identification, calibrated conductivity or mass density. The plots use the phantom outline for evaluation only.

## Single antenna per node

The generated viewers are fixed_H/density.html, fixed_V/density.html, density.html and slices.html.

Open the generated HTML locally. Drag to rotate, choose a plane and move its cut. Use the three menus to compare the reference and reconstructions. The HTML and full precision arrays are local build products. The PNGs and JSON summaries are also available separately.

![Fixed tangential antenna only](fixed_H/density.png)

Each single-channel reconstruction keeps just HH or VV across the whole simulated ring. H follows the circumference and V follows the cylinder axis. Neither case models the dev board, chip antenna pattern, cable or ground plane. The three [USB-C receiver boards](../../../firmware/c3_iq_align/TIMING.md#single-chip-antenna-test) can test changes in received power and repeatability. They cannot supply the full array data. Use one fixed orientation throughout a test and recalibrate after rotating.

## What the additional levels buy

The table gives prediction error in dB RMS on the same 1,068 opposite-side links. Training excludes the held-out receivers in either role. Each column predicts its own channel combination. For a fixed orientation the observations themselves change, so the difference between columns includes polarization-dependent fading.

| Data used for fit | H only | V only | Dual |
|---|---:|---:|---:|
| Same level only, 704 links | 2.55 | 3.72 | 2.15 |
| Cross-level only, 4,672 links | 1.96 | 2.76 | 1.59 |
| Transmission, all 5,376 opposite links | **1.92** | **2.71** | **1.55** |
| Synthetic interference, 5,376 pairs | 2.13 | 2.99 | 1.80 |

![Dual-polarization inter-level attenuation and link prediction](levels.png)

The 28% dual-channel reduction from including cross-level paths also benefits from many more observations. The same-level map actually scored slightly higher against the nominal torso envelope (0.684 versus 0.650). More accurate link prediction alone does not establish finer spatial resolution.

* **Transmission** uses azimuth separation ≥120°. The log ratio of empty to loaded field norms, pooled over frequencies and selected channels, drives a nonnegative, smoothly regularized straight-ray inversion. The 21 × 21 × 15 grid has 20 × 20 × 28 mm spacing. Intermediate levels are estimates. The inverse model approximates the full-wave propagation.
* **Reflection** uses 5,312 same-side paths at ≤60°. It coherently backprojects torso-minus-empty fields with free-space vector steering per frequency and combines magnitudes by RMS. This predicts scattering strength, so no transmission error is assigned. Both angular groups include multipath. Intermediate angles appear in the all-receiver field image.
* **Interference** combines complex single-source fields from different levels at equal total input power and 0°, 90°, 180° and 270°. Opposite-phase power differences isolate the cross term. Half the log visibility ratio approximates mean path loss. This reuses existing measurements and assumes perfect relative phase. It supplies no independent simultaneous-transmitter evidence. Its dual map correlates 0.984 with transmission.

Dual-channel correlations with simulated conductivity within the nominal ellipse were 0.172 for transmission, −0.155 for reflection and 0.169 for interference. The solver used neither the ellipse nor conductivity labels during fitting. See [dual](density.json), [H](fixed_H/density.json) and [V](fixed_V/density.json) for all scores. JSON holdout errors use natural log amplitude units, converted here by 20/ln(10).

## Solver agreement and record duration

![Matched solver comparison](comparison.png)

The adaptive runs produced 140–180 samples. All differences use the same first 140 samples (4.283 ns). The [Rust comparison](comparison.json) uses 48 Rust ems runs, eight transmitting sites at z ≈ +28 mm, both transmit orientations, all eight receiver levels and three scenes. One complex scale per frequency is fitted on empty fields. Relative complex error was 0.224% for torso scattering and 26.4% for the much weaker insert difference. Magnitude volume correlations were 0.999999 and 0.9982. Shared modeling errors can produce very similar images.

In the [full openEMS reconstruction](full.png) the insert peak at (120, 50, 0) mm missed (79, 12, 0) mm by 55.9 mm. The [fixed-duration check](time_window.json) on TX128H at 2.437 GHz changed the openEMS insert-to-scattering ratio from −120.7 dB at 4.28 ns to −91.0 dB at 13.10 ns. That one trace stabilized around 9 ns. The original run missed late arrivals. The next sweep is configured for 1,700 fixed steps in a separate cache. It has not been run across the full array. Check convergence on multiple heights before committing to the full sweep.

## Reproduce

Run common_matrix.py in the original sweep directory containing suite.py and runs/. Copy matrix_all.npz into build/. From the repository root with the Python environment active, run the following. Rust sample caches can be regenerated with em/torso32/rust_subset.py using EMS_BIN. The separate window_check.py requires both solvers to regenerate uncached traces.

```sh
python em/torso32/ring_image.py build/matrix_all.npz
python em/torso32/ring_image.py build/matrix_all.npz --rust build/rust_subset
python em/torso32/show_ring.py
python em/torso32/density.py build/matrix_all.npz
python em/torso32/show_density.py
for axis in H V; do
  python em/torso32/density.py build/matrix_all.npz "$axis"
  python em/torso32/show_density.py "$axis"
done
```
