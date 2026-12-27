# SAWAIZ | Engineering update · 27 December 2026

**Synthetic Aperture Waveform Array Interferometry for Zonal Imaging**

This supplement to RingLab_conversation.zip covers the discussion from “Where does the 40 mm resolution come from?” through the decision to populate a three-axis magnetometer on every node. It records proposals and decisions. No running simulation output or bench measurements were available in the discussion.

## Changes since RingLab

| Subsystem | Previous export | Current direction |
|---|---|---|
| RF selection | Six patch probes, SP8T and two reference ports | Two orthogonal feeds on one driven hexagon, SPDT and one passive broadband patch. A separate phase reference remains unresolved. |
| Housing | Magnetic attachment | Two interlocking PETG halves with printed registration and snap joints. No magnets, metal fasteners or radome. |
| Magnetic excitation | None | Three-turn perimeter transmitter with bipolar H-bridge control. TC118S is a cost candidate, DRV8837 an alternative. |
| Magnetic reception | None | Multiple PCB pickup loops on ESP32-C3 ADC1 plus an MMC5983MA on **every node**. The amplifier remains optional. |
| Imaging | Active microwave scattering | Add passive RF emission localisation, static vector field mapping and driven magnetic response experiments. |

Keep the 60 mm finished hexagon, 64 inward-facing modules per layer and approximately 1.22 m diameter. Offset alternate layers by 2.8125° with 51.96 mm nominal vertical pitch. Keep the universal front spacer and curvature-specific rear. Removing the magnets also removes a major local source of magnetometer bias.

The logo concept uses a staggered blue hexagonal cylinder, intersecting wavefronts and a highlighted Z. The name and concept were chosen during this interval.

## Resolution and reconstruction

At 2.45 GHz in air, the wavelength is 122.36 mm. In the ideal single-scattering model the spatial frequency magnitude is q = 2k sin(θ/2), with k = 2π/λ. At full backscatter the shortest sampled half-period is π/(2k) = 30.6 mm. A 40 mm half-period corresponds to about 100° scattering. The original 40 mm estimate was a rounded λ/3 heuristic. It remains an ambitious target, with no demonstrated two-point resolution.

A single ring has weak elevation discrimination and can confuse targets above and below its plane. Staggered layers add elevation baselines. Compare a central point scatterer with points halfway to the wall and near it. Measure the X, Y and Z point-spread widths, sidelobes and two-target separation at 20, 30, 40, 60, 80 and 120 mm. A 10 mm voxel grid is a display and sampling choice. Report physical resolution separately.

The proposed viewer combines 3D contrast volumes with XY, XZ and YZ slices. The sphere, cylinder and phantom illustrations were synthetic. Evaluate phase errors, multipath and strong-scatterer artefacts before interpreting reconstructed contrast as quantitative permittivity.

## IQ compression and USB

1. On each receiver, use a known excitation, correct timing and carrier offset, extract complex coefficients by correlation or FFT, then average only phase-aligned repetitions. Keep calibration, gain, timestamps and noise estimates. Preserve occasional raw captures to measure information loss.
2. On the host, assemble H over transmitter and receiver angle, height, polarisation, frequency and time. Subtract a phase-aligned empty-cylinder reference. Account for the half-pitch row offset before comparing angular modes across layers.
3. Test angular Fourier transforms, vertical cosine transforms, temporal differences, low-rank models and quantisation. At kR ≈ 31, 64 angular samples leave little room for automatic high-order mode removal. Compare reconstructed detail and residuals against the uncompressed data.

The Fourier transform alone preserves sample count. Selecting bins discards off-bin waveform information. At the hypothetical 20 MSPS and 8 bits each for I and Q, raw traffic is 320 Mb/s per receiver. Native USB Full Speed has a 12 Mb/s line rate. Continuous IQ access, phase stability and achievable payload still require experiments.

With two feeds at each end, one ring has 4,032 directed paths and 16,128 polarisation configurations per frequency. At 64 bins and four bytes per complex coefficient, one scan is 4,128,768 bytes. Ten scans/s implies 330.3 Mb/s aggregate or 5.16 Mb/s per node before overhead. The proposed 4–16× further reduction is unverified. Benchmark acquisition timing and hub topology separately.

## Magnetic and EMI experiments

- **DC and slow fields.** Each ring provides 192 magnetometer components at 64 positions. Calibrate offsets, gain, sensor orientation and temperature. Rotate measurements into common cylinder coordinates. Compare positive, negative and zero coil currents to separate the driven response from static bias. Start with low-frequency excitation within the measured sensor bandwidth.
- **Faster fields.** Compare a single-turn pickup, a roughly five-turn pickup and an optional figure-eight gradiometer. Concentric planar loops share an axis. A gradiometer can reject uniform background. Use biased, protected and filtered ADC inputs. The ADC scans channels sequentially. Test one channel at a time for coherent detection. Reserve an input for actual TX current.
- **Bipolar drive.** Compare pulses, swept tones and switch-off decay. Test angular current weights proportional to cos(mθ + φ) for grouped excitation. Verify logic levels, current limiting, switching rate, decay, heating and USB supply margins before expanding beyond one node.
- **Sensitivity.** The example three-turn 54 mm equivalent coil at 100 mA produces about 0.56 nT on axis at 600 mm in free space. The discussion used roughly 40 nT RMS magnetometer noise. Secondary fields may be much smaller. Characterise the direct field and residual noise on a short baseline before attempting full-cylinder imaging. A 20 kHz drive belongs to the pickup-loop experiment, outside the proposed magnetometer acquisition rate.
- **Passive RF EMI.** Compare emissions from powered boards under different loads and shielding conditions. The patch can sample accessible 2.4 GHz emissions. Component-level near-field mapping and arbitrary internal current reconstruction remain beyond what the proposed boundary measurements establish.

## First prototype checks

1. Model the patch with actual ground stack, passive PCB and terminated perimeter traces. Compare against a coil-free control. Check matching, isolation, vector fields and phase centre.
2. Model low-frequency coil coupling and ground-plane eddy currents separately. Measure feedthrough, ADC recovery after pulses, and sensor noise with USB, Wi-Fi and the bridge individually enabled.
3. Verify repeatable complex RF acquisition on the selected C3 silicon. Compare background subtraction and compression against raw reference captures.
4. Proceed to grouped excitation only after detecting a repeatable target-induced change above drift and direct coupling. Keep microwave and magnetic reconstruction tests separate until both are calibrated.

## Cost snapshot

The accompanying CSV reproduces the last discussion estimate. The unrounded line items total $6.588 per node or $421.63 for 64, approximately $422. Prices and quantities have not been rechecked. The magnetic transmitter and ADC budget leaves little allowance for gain, precision sensing or extra PCB layers. Hubs, cables, shipping, taxes, labour and optional amplifiers are excluded.
