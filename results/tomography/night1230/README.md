# Chimera overnight results, 30 December 2026

Both scheduled jobs were running when these tables were copied at 00:54 CET. The CSVs are interim snapshots. Raw checkpoints remain on Chimera under `C:\Users\sawaiz\radarTomography\night1230`.

## How much of the insert response arrives late?

The [openEMS run](../../../em/torso32/night_ring.py) uses 32 tangential transmitters, four per level. Each of its 96 cases records 255 receivers, both field components, and 13 frequencies on a 32 × 8 ring. Each transmitter needs three matched scenes (torso, torso with a 30 mm insert, empty). At the first check, 10 cases had finished and three complete sets were available.

[Window data](windows.csv) show the strength of the insert difference relative to the torso scatter, in dB. Each entry below is the median over the 13 frequencies. All three columns use prefixes of the same 1,700-step run and the same prefix for all three scenes.

| TX | 4.28 ns | 9.21 ns | 13.06 ns |
|---|---:|---:|---:|
| 128 | −120.66 | −91.02 | −91.03 |
| 164 | −127.80 | −91.04 | −91.04 |
| 200 | −143.31 | −95.15 | −95.14 |

The early cutoff suppresses the insert signal by 30–48 dB at these sites. Across all 39 site-frequency pairs the change from 9.21 to 13.06 ns is under 0.018 dB in magnitude. The ratio is 20 log10 of the norm of insert minus torso divided by the norm of torso minus empty. Stability of this scalar does not establish phase convergence, detectability in noise or accurate localization. Keep the full duration for the remaining levels before considering a shorter sweep.

## Three C3 boards with room reflections

The [batch driver](../../../firmware/c3_iq_align/night_c3.py) and [OpenCL kernel](../../../firmware/c3_iq_align/night_c3.cl) simulate one fixed antenna per board. A and B face across a 0.9 m path with an object midway. C views it obliquely. Each batch runs 192 paired captures. The RTX 3070 generates synthetic ADC words, then the [host IQ estimator](../../../firmware/c3_iq_align/rotate_iq.py) checks the training field and payload.

The [batch summary](summary.csv) contains 260 of 396 batches. For a balanced comparison, use only the seven complete center frequencies (2,412, 2,417, 2,422, 2,427, 2,437, 2,452 and 2,462 MHz). Each includes three senders, four scenes and three rates. The eight partial batches at 2,432 MHz are excluded.

| Rate | Accepted pairs | Windows containing the required 48 µs | Acceptance |
|---|---:|---:|---:|
| 16 MS/s | 16,128 | 16,128 | 100% |
| 40 MS/s | 16,128 | 16,128 | 100% |
| 80 MS/s | 12,096 | 12,096 | 75% |

At 40 MS/s the median amplitude changes versus empty were −12.11 dB for water, −6.36 dB for the arm and −2.18 dB for metal. For each direction of the A–B link, compute 20 log10 of the scene-to-empty ratio of median amplitudes (`amp1` for senders 0 and 1), then take the median of the 14 direction-frequency ratios. These values depend on assumed transmission and reflection coefficients. They are unsuitable as measured material signatures.

The model uses a shared random packet delay of 0–160 µs and 12 µs standard deviation of receiver timing variation. It reuses random draws across rates, frequencies and objects for each sender, so counts are paired comparisons. The lag and phase columns retain propagation and room effects. They cannot be interpreted as pure estimator errors. The [earlier controlled test](../../../firmware/c3_iq_align/ROTATION.md#sample-rate-comparison) separates timing and phase errors on synthetic reference waveforms. Start physical testing at 40 MS/s and check repeatability before trying 80 MS/s.

## Reproduce or resume

From the repository root with NumPy, SciPy, PyOpenCL, an OpenCL-capable RTX 3070 and openEMS installed, run each job separately. The GPU driver selects the RTX 3070 by name. On Windows, the ring runner looks for openEMS under `C:\opt\openEMS` or on PATH.

```sh
python -u em/torso32/night_ring.py
python -u firmware/c3_iq_align/night_c3.py
```

The scripts write `fixed_1700_H32` and `c3_results` next to their respective source files. Each directory contains progress.json. Existing checkpoints are reused. Start with fresh output directories if the model or solver settings change.
