# Does a lower-band trigger help localization?

**The 30 mm inclusion remained unresolved.** In this simulated torso the lower band discriminated changes better at intermediate precision. The trigger alone did not make the 2.4 GHz location reliable. [Open the offline 3D viewer](change.html), inspect [all numerical volumes](volumes.npz), or compare the [ideal run](../night1230/vector/README.md). The no-change control is deliberately shown with its own peak normalization. A bright point is possible even with no inclusion.

![Comparison of original and drifted volumes](comparison.png)

## Independent detection and location checks

|Effective SNR per scan|Phase SD|Gain SD|Delay SD|Low hits / false alarms|High hits / false alarms|Low AUC|2.4 GHz median miss after low trigger|
|---|---:|---:|---:|---:|---:|---:|---:|
|35 dB|5°|0.3 dB|100 ps|0 / 2|9 / 3|0.514|No trigger in 32 trials|
|60 dB|0.1°|0.01 dB|5 ps|31 / 12|4 / 2|0.744|160.3 mm (10 triggers)|
|85 dB|0.002°|0.0003 dB|0.1 ps|128 / 5|122 / 5|1.000|39.4 mm (32 triggers)|
|110 dB|0.0001°|0.00001 dB|0.01 ps|128 / 4|128 / 3|1.000|30.1 mm (32 triggers)|

Each detection column counts hits out of 128 insert trials and false alarms out of 128 independent unchanged trials. Thresholds use the 95th percentile of a separate 128 baseline trials per setting. AUC compares the rank of an insert score to unchanged scores, with 0.5 indicating chance. The observed false-alarm rate can depart from the nominal 5%. See [all three statistics](detection.csv). Power, phase, gain and delay change together, so no single SNR threshold can be inferred.

The localization ensemble uses the first 32 changed trials per setting, three high-band tones at 2.400, 2.437 and 2.480 GHz, a 10 mm search grid and the earlier [estimated shadow outline](../night1230/nonlinear/README.md) at 50% support. Only a low-band trigger releases a location. No triggered peak was inside the true 15 mm radius. Unmasked peaks often land at the search boundary. The viewer shows the first held-out trial with all 13 tones. It includes masked diagnostic views even if the gate is closed. [Repeatability](ensemble.json) and [full-band first example](cascade.json) answer different questions.

## Receiver assumptions

Use the previous 32 × 8 ring, 32 H transmit sites, H/V receive, same 8,160 paths. The 915 MHz data come from Rust ems and the 2.4 GHz data from the saved openEMS matrix. Replaying full complex fields preserves the direct path, body scattering and their interference. Adding errors to the weak difference alone would miss calibration leakage. No new torso FDTD sweep was necessary.

* The reference is empty plus scattering. For the changed scene add the simulated insert difference. Apply multiplicative error to the full later scan. Add circular complex Gaussian noise with variance for two independent scans combined, referred to overall reference RMS. The stored reference is treated as exact for fitting and weighting.
* The table gives one standard deviation per TX and RX. Draw independent TX phase, gain and group delay per slot. Apply a stationary RX drift process with 0.98 correlation between slots, plus per-link, per-tone phase jitter at half the stated SD. Both receive components share this drift. Group delay introduces a linear phase slope around the middle tone. Band errors are independent. There is no motion, room change, clipping or uncorrected random reboot phase. The lowest setting is an illustrative calibrated bench stress test and may be optimistic for independent C3s. The higher settings are sensitivity controls. None is a measured board specification.
* Fit a single complex correction per TX and tone using nearby links (azimuth cosine above 0.866). Detect on opposite links (at least 120°). Sum residual energy weighted by estimated drift and noise variance. This diagonal weighting does not remove all correlation. Compare to raw and corrected energy. No insert data enter the calibration, outline or threshold. Use both polarizations for normalized high-band vector migration. Score the true position only at the end.
* Clean maps reproduce the earlier 30.1 mm and 63.6 mm peak errors. Both exceed the sphere radius. The experiment assesses one change in one stationary synthetic body. It cannot establish physical detectability or tissue resolution. Measure empty-to-empty drift with the [four-board fixture](../../../firmware/c3_iq_align/SUPERMINI.md) before tuning a detector to hardware.

## Reproduce

From the repository root, cache rust915.npz and matrix_H.npz under build/night_final using the [previous run](../night1230/vector/README.md). The Rust code uses the standard library only. Keep the two binary inputs, CSV files and example fields together.

```sh
mkdir -p build/replay
(cd build/replay && python ../../em/replay/prepare.py ../night_final && \
  rustc --edition 2021 -O ../../em/replay/replay.rs -o run && ENSEMBLE=1 ./run)
python em/replay/images.py
python em/replay/ensemble.py
python em/replay/report.py --local
```

On Chimera run prepare.py from radarTomography with no argument to use the archived job folders. Run the same Rust program there. Put its eight CSV files under build/replay/chimera and omit --local to check all the scores against the local replay. To regenerate the independent antenna sensitivity screen, run supermini.py in a fresh directory with EMS_BIN pointing to Rust ems on Unix or the configured Chimera WSL path on Windows. Copy its five NPZ files into build/replay and run python em/replay/pattern_view.py.

## Verification

Chimera ran the stand-alone Rust replay with rustc 1.101.0 on WSL. Its 3,072 trials across two bands and four profiles reproduced the local scores within relative tolerance 1e-6. The 3D images and ensemble were computed locally from the same deterministic replay. The SHA-256 of the transferred Chimera score archive was 981d6ddc1d3103b9f265dd943d2f374d4aba111c681bd2be541c3631dbb0eb54. The Super Mini field sweeps ran separately on Chimera using Rust ems. The simulated pattern has not been applied to the ideal ring or measured on hardware.
