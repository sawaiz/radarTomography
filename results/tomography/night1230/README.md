# Chimera overnight results · 30 December 2026

Both tasks exited with status 0. The three-C3 simulation finished at 01:10 CET after about 50 minutes. The openEMS job finished at 04:38 CET after 4 hours 18 minutes. The raw checkpoints remain on Chimera under `C:\Users\sawaiz\radarTomography\night1230`.

## Did late arrivals improve the 3D reconstruction?

**The longer window recovered a stronger insert signal, but the simple attenuation inversion became less accurate.** Download the [interactive 3D viewer](density.html) and open it locally to rotate and cut through the volumes. It includes both windows for transmission, reflection, synthetic interference, same-level and cross-level paths. The full arrays are available for [4.28 ns](short/density.npz), [13.06 ns](long/density.npz) and the [insert difference](insert.npz).

![Matched 3D slices](density.png)

The [fixed-duration run](../../../em/torso32/night_ring.py) completed 96 cases covering four tangential transmitters at each of eight levels. For each transmitter, openEMS simulated an empty ring, torso and torso with a 30 mm insert, recording H and V components at 255 other sites. We selected H at both ends for comparison with fixed antennas. Both inversions use the same 32 sites, 13 frequencies, grid, regularization and 536 held-out links. The older 64-site H result gives context and changes the aperture sampling.

| Quantity | Previous 32 H, 4.28 ns | New 32 H, 13.06 ns | Previous 64 H, 4.28 ns |
|---|---:|---:|---:|
| Transmission error on unseen links, dB RMS | 1.99 | 2.31 | 1.92 |
| Same-level only, dB RMS | 2.67 | 3.17 | 2.55 |
| Cross-level only, dB RMS | 2.03 | 2.36 | 1.96 |
| Synthetic interference, dB RMS | 2.27 | 2.61 | 2.13 |
| Transmission vs torso envelope, Pearson r | 0.638 | 0.590 | 0.645 |
| Transmission vs conductivity inside the envelope, Pearson r | 0.154 | 0.120 | 0.168 |

The two transmission maps correlate at 0.979. The 21 × 21 × 15 voxel values represent relative RF attenuation. Their spacing of 20 × 20 × 28 mm describes the grid. These volumes cannot support mass density, quantitative conductivity or organ identification. For method details see the [original inversion](../overnight/README.md), [matched short](short/density.json), [long](long/density.json) and [comparison](comparison.json) metrics. The per-window JSON stores holdout errors in natural log amplitude units. The comparison JSON uses dB.

### Lung insert

![True insert position and reconstructed peaks](insert.png)

The [window table](windows.csv) compares the ratio of insert-minus-torso to torso-minus-empty field norms, pooled over receivers and both RX components. Across 416 site-frequency combinations the median paired increase from 4.28 to 13.06 ns was **52.64 dB**. From 9.21 to 13.06 ns the largest absolute change was 0.034 dB. This tests magnitude convergence only.

The HH matched-field image moved its peak by one 10 mm voxel, from (100, 40, 0) to (90, 40, 0) mm. The target center is (79, 12, 0) mm. The miss fell from 35.0 to 30.1 mm, still outside the 15 mm radius. A check using the first 140 samples of the new run gave the same short-window peak and 0.99998 image correlation with the previous short-window result. The earlier 55.9 mm miss used 64 transmitters and both polarizations, so it is not a matched baseline.

The straight-ray inversion assigns all received attenuation to the direct path. Late scattered energy can violate that approximation. A useful next test is a separate early-field envelope fit and a late-field residual fit using a heterogeneous propagation model, scored on the same unseen links.

## Three C3 boards

The [GPU driver](../../../firmware/c3_iq_align/night_c3.py) and [OpenCL kernel](../../../firmware/c3_iq_align/night_c3.cl) model individual chip antennas, direct paths, 32 room returns and an object midway between A and B. Each of the 396 [batches](summary.csv) contains 192 synthetic pairs across 11 channel centers, three sender choices, four scenes and three sampling rates. The GPU synthesized ADC words. The [host estimator](../../../firmware/c3_iq_align/rotate_iq.py) processed them.

| Rate | Accepted pairs | Acceptance |
|---|---:|---:|
| 16 MS/s | 25,344 / 25,344 | 100% |
| 40 MS/s | 25,344 / 25,344 | 100% |
| 80 MS/s | 19,008 / 25,344 | 75% |

All 6,336 rejects were out-of-window pairs at 80 MS/s with missing or truncated training fields. At 40 MS/s the median A–B amplitude changes were −12.11 dB for water, −6.40 dB for the arm and −2.20 dB for metal. These are the medians of 22 direction-frequency ratios of each scene's median amplitude to its empty reference. The model assumes transmission and reflection coefficients. These numbers cannot identify materials on real boards. Phase and lag residuals include propagation and room effects.

### Testing a later 80 MS/s trigger

On Chimera we repeated channel 6 (2,437 MHz) with the same random draws and a 16 µs lead. The four scenes share the same timing draws per sender. The counts below are per scene.

| Sender | Original 32 µs lead | Optional 16 µs lead |
|---|---:|---:|
| A | 145 / 192 | 167 / 192 |
| B | 147 / 192 | 157 / 192 |
| C | 140 / 192 | 158 / 192 |
| Total | 432 / 576 (75.0%) | 482 / 576 (83.7%) |

The simulated TX delay is uniform over 0–160 µs with 12 µs Gaussian receiver skew. A separate 100,000-pair window test found 73.50% vs 82.86% under that distribution and **99.96% vs 98.37%** for lighter 0–60 µs delays. Starting later trades early arrivals for delayed ones. Keep 40 MS/s for initial measurements. Try [the optional late mode](../../../firmware/c3_iq_align/ROTATION.md#late-capture-at-80-mss) when the 80 MS/s pilot repeatedly runs past the capture end. The physical C3 experiment is still pending.

## Reproduce

Use the original run's matrix_all.npz and the new fixed_1700_H32/matrix_H.npz in the following commands. The scripts use NumPy, SciPy and Matplotlib. The last command requires PyOpenCL and an RTX 3070 for the GPU replay. Omit its GPU option to run only the timing-window test.

```sh
python em/torso32/compare_night.py build/matrix_all.npz build/night_final/matrix_H.npz
python em/torso32/show_night.py
python firmware/c3_iq_align/check_late80.py --gpu-output build/late80-replay
```

The viewer and plots can also be regenerated from the committed arrays by running only show_night.py. To regenerate raw data, run em/torso32/night_ring.py with openEMS and firmware/c3_iq_align/night_c3.py with PyOpenCL. Each job reuses checkpoints next to its source. Use fresh directories if changing the geometry or solver settings.
