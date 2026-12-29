# Five-band panel radar study

Open [the offline viewer](explore.html) to compare the same realization across frequency, distance and calibration cases. See [100 sites](human.png), [sampling density](density.png), [leakage](leakage.png) and [all means](summary.csv). The simulation tests how well a panel can recover a static outline at a supplied depth. No depth search, motion tracking or detection threshold was fitted.

## What changed

- The same staggered array spans 611.8 × 502.0 mm between extreme phase centres. The main run uses 10 × 10 sites with 64.4 mm pitch. At 2 m a second run redistributes 400 sites over the same bounds. This requires smaller elements or switchable subelements.
- Each site transmits alone at 15 dBm with all other sites receiving. Each frame has 1 ms total illumination, about 31.6 µJ, split into 10 or 2.5 µs per transmitter. Switching overhead is excluded. All receivers operate simultaneously. The denser array benefits from more independent receivers. Per-element gains are 3 dBi each way with 6 dB total link losses, fixed across frequency. This holds panel footprint, transmit energy and element gain constant. Effective collecting area varies with wavelength.
- The human is a synthetic, approximately 1.77 m front surface made from ellipsoids and tapered limbs. Random off-grid scatterers have depth relief and independent random phase with unit expected total cross section in square metres. Positions and scattering phases are paired across bands. Five independent scenes for 100 sites and three for 400 sites. The model omits dielectric tissue, clothing, specular scattering, multiple reflections, wall clutter, motion and RF front-end saturation.
- Each link sums complex spherical waves over the scatterers using both path lengths with inverse distance spreading and radar-equation amplitude λ/(4π)^(3/2). The receiver noise figure is 8 dB with −174 dBm/Hz thermal density and matched integration. Scene and blank have independent noise. Complex backprojection uses exact spherical distances to one flat plane, without a body outline prior. Only the scoring uses the target mask.
- Phase errors are Gaussian per TX and RX chain, fixed within a frame. The 10° case gives about 14° RMS per link. Direct coupling amplitude follows inverse element spacing with −40 dB power coupling at 64.4 mm. A paired blank removes its static component. The baseline assumes independently tracked leakage with residual link changes of 0.3% RMS amplitude and 0.3° RMS phase. This is optimistic if the same oscillator errors affect the blank. Better and worse scale residual voltage by 0.1 and 10. The model assumes linear unsaturated capture and no phase drift during a shot. These calibration values are sensitivity assumptions, **unmeasured on C5**. At 100 sites average residual power was −78.6 dBm. Measure blank-to-blank changes and ADC clipping before interpreting range.
- The screen uses individual tones. Every distance is a separate experiment. Frequency stepping and depth resolution are outside this test.

## Reading the pictures

The continuous horizontal point width is computed independently by a half-power root search at broadside. It excludes replicas. The human image grid uses 8 mm pixels, so the smallest 60 GHz spots are undersampled. Images and scores use 2 cm RMS Gaussian smoothing of power. The display spans 20 dB below each image's own 99.95th percentile. Scores use unclipped power. AUC is the chance an inside pixel outranks an outside pixel within this fixed 1.50 × 2.17 m crop. A bright central blur can score well even if limbs are missing. Replicas outside this crop are unpenalized. Changes in replica position with distance can improve this score despite poorer resolution. The CSV reports sample standard deviations across trials. The last two columns give mean signal and baseline leakage across the link matrix including zero diagonal, averaged in dB over trials.

## Reproduce

From the repository root, with NumPy, SciPy, Matplotlib and Pillow installed, run

```sh
.venv/bin/python tomography/panel_human.py
.venv/bin/python tomography/panel_human.py 20
.venv/bin/python tomography/panel_human_report.py
.venv/bin/python tomography/check_panel_human.py
```

The first trial complex link matrices before impairments and after baseline subtraction, coordinates and image powers are saved under build/panel_human. The viewer and cache are locally generated. Tests check reciprocity relative to signal norm, reconstruct three pixels independently per saved matrix, and verify viewer coverage.
