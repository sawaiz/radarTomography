# Torso reconstruction with early transmission and late echoes

Open [the interactive viewer](density.html) offline. Rotate the linked volumes, select maps and use the cutaway and plane controls. [Central slices](slices.png) use the same scale across reconstructions. [Numerical volumes](density.npz) are indexed X, Y, Z, with coordinates in pos_mm. The recovered quantity is an effective attenuation proxy. Conductivity in S/m is for scoring only.

## Comparison

|Map|Envelope r|Interior r|Inner 80% r|Full loss RMSE dB|Late field relative error|
|---|---:|---:|---:|---:|---:|
|Previous short|.638|.154|.196|—|—|
|Previous long|.590|.120|.138|2.307|.994|
|Early only|.623|.132|.162|2.388|.994|
|Starting map|.820|.175|.221|4.095|.973|
|Shape prior + early|.755|.124|.155|2.542|.981|
|Single scattering|.779|.187|.251|2.725|.551|
|Multiple scattering|.779|.184|.246|2.717|.468|

Pearson r uses all-link maps against the previous elliptical evaluation mask or against conductivity inside that mask. The core check scales both mask radii. At 60% the starting map scores .252 and the nonlinear map .168. The shadow outline alone scores .918 against the envelope. Much of the improvement comes from fitting a smooth shape. Bright axial columns and end effects persist. These results do not demonstrate recovery of organs.

Prediction errors use a separate fit that excludes the test receiver group from both ends of training links, including outline and gain estimation. The previous full-window RMSE reproduces to 2.306637 dB. Short-window errors use a different target and are omitted. Late error is the complex residual norm divided by observed norm on 274 held-out paths, using the nonlinear forward operator except for single scattering, which uses its own operator. Predicting zero gives 1. See [metrics](metrics.json) for both operators and all core checks. The 536 held-out opposite paths use the same straight-ray readout for every fit. These are spatial checks within one phantom.

## Method and limits

* Chimera fixed_1700_H32, 425 samples over 13.06 ns, 32 active TX positions across eight layers and 255 receivers per TX. HH only. Each empty-path absolute peak sets a cosine fall from +0.4 to +0.8 ns. The complementary windows sum to the archived spectra within relative norm 1e-6 before export. Late data use full minus exported early. This split needs the original broadband traces. The 13 narrowband tones alone cannot provide this timing. Overlapping arrivals can leak across the gate.
* Use early log amplitude loss pooled over 13 frequencies on 2,688 paths separated by at least 120°. Fit eight smooth ellipses to the early shadow transition on chords with 65–210 mm offset, assuming a 0.45 Np edge and 0.01 Np/mm slope. Mean inferred semiaxes are 168 and 118 mm. Multiply the soft support by the smoothed early volume with a small floor. The insert channel and phantom labels never enter the fit.
* Use complex late torso minus empty on 1,376 paths within 30°. Median retained scattered energy is 85.8% there and 0.73% on opposite paths. Approximate the late return on these same-side links by the scattered field. The model does not simulate the gate itself.
* At each frequency solve U = (I − G diag(c v))⁻¹ B with scalar outgoing free-space Green functions, zero self-term, c = −4i mm per unit proxy, and v a blurred sample of the 21 × 21 × 15 grid on 540 supported cells at 40 × 40 × 56 mm spacing. Predict Bᵀ diag(v) U with one fitted complex gain per tone. Setting c to zero gives the single-scattering control. L-BFGS-B minimizes early mean squared error plus 0.045 times mean normalized late squared error with smoothness and outline penalties. The reciprocal gradient passes a directional finite difference check.
* Coupling, shape family and weights are modeling choices. The scalar inverse omits vector polarization, detailed antenna response and tissue dispersion. Grid pitch is not resolution. Next test a calibrated vector model against independent phantom changes before interpreting internal detail.

## Reproduce

On Chimera run `python gate_night.py fixed_1700_H32 gated.npz` from night1230. Copy gated.npz and the matching matrix_H.npz to build/night_final. From the repository root with NumPy, SciPy and Matplotlib installed, run

```sh
python em/torso32/nonlinear_night.py
python em/torso32/show_nonlinear.py
```

The previous long and short density archives must be present. The script verifies the previous full reconstruction before scoring.
