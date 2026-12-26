# RingLab • 32-port microwave imaging project
## Research question
How much spatial information can a low-cost 609 mm aperture recover from a stationary object? Estimate position, shape and eventually complex permittivity from coherent measurements around the object. First establish a best case for the actual measurement geometry, then price the improvements from more height samples, bandwidth, polarization or simultaneous receivers. Prefer a result that survives noise, calibration drift and scattering over a visually sharp reconstruction on one synthetic target.

The original motivation was inexpensive 3D environmental sensing for a small aircraft. We considered stereo cameras, phone processors, FPGA vision, fixed and switched patch arrays, low-cost 5.8 GHz FMCW and Wi-Fi MIMO. The project narrowed to a stationary ring that can move vertically. The ring offers controlled multistatic geometry and repeatable measurements for inverse scattering. Airport millimeter-wave surface imaging was an analogy. This experiment does not establish performance inside a person. Start with bench phantoms.

## Decision record
| Stage | What we learned or selected |
|---|---|
| ESPARGOS reference | Adopt 60 mm pitch and a 2.4 GHz starting band. The early 4 × 2 flat array used two switchable slant feeds. Original patch copper was not replicated. |
| Mag60 A | Independent XIAO ESP32-C3 modules, coax patches and printed magnetic frames. Useful for testing Wi-Fi packet sensing. The housing and patch are obsolete for the 32-ring. |
| B | Move the bare C3 to a 59 mm antenna PCB. Add USB and optional pogo links. Clock offsets and packet phase limit interferometry. The 16-tile drawing is historical. |
| C | Common 40 MHz reference and switched RF pilot. A frequency reference suppresses drift but leaves path delay and radio phase offsets. The pilot bypasses some antenna-path errors. |
| D | Explored a custom USB-C hub and fixed private harness. The preferred passive option sends 2.4 GHz directly through one coax to each centrally located receiver port. No power or digital link at the antenna. Cable loss and phase now enter calibration. |
| VNA32 A | Replace individual Wi-Fi radios with one stepped coherent source, a switch network and four analog detectors. Fewer radios, slower scan. Independent multi-port processing happens after acquisition. |
| Future | Test 5–6 GHz only with a retuned element and revised sampling. Evaluate a wider sweep, a second polarization, multiple rings and a moving aperture as independent changes. |

The historical budgets were approximately USD 80 in fitted parts for one VNA and USD 188–232 per assembled board for two, excluding cables, mechanics, verification and redesign. They are planning figures, not current quotations. The 196 × 146 mm main board is a placement and connectivity draft. Only the passive patch and the phase test coupon have separate fabrication previews. No RF performance is measured. The archived VNA notes contain the detailed component choices and open issues. The active USB-C board is unfinished.

## Coordinate system and physical model
* Coordinates in mm. Ring center is (0,0,0), z up. Antenna 1 at +y, increasing clockwise from above. With a = 2π(i−1)/32, facet center is R(sin a,cos a,0), R = 30/tan(π/32) = 304.595 mm. Normal points inward. Adjacent axes differ by 11.25°. The chord between adjacent centers is 59.711 mm. The across-flats opening is 609.19 mm. The original 60 mm number is the polygon side, not this chord.
* Use Ring32.csv for nominal locations. The true phase centers are frequency and angle dependent. Rear-view board right is (cos a,−sin a,0), down is −z. Passive Rev D has a 59 mm square 1.6 mm board, 33.3 mm masked disk facing inward, rear ground, one offset feed at (+3.8,+3.8) mm in the rear view, 0.65 mm drill. Check actual assembly orientation and connector-plane sign. Use hardware/Mag60D/Passive as the geometry source.
* Sweep 2.400–2.480 GHz in 81 steps of 1 MHz. At 2.442 GHz wavelength is 122.77 mm. At 80 MHz bandwidth the conventional c/(2B) range scale is 1.87 m. The 1 MHz increment gives about 300 m periodicity in total propagation length. Neither quantity is the focused transverse spot size. There is little independent time-of-flight separation across an object this small.
* Move the whole ring to z = −300 through +300 mm in 20 mm steps for the current 31-plane simulation. Repeat at 10 mm spacing to test convergence. A proposed 2 m travel at 10 mm has 201 positions including both endpoints. A person-sized moving scan is only a longer-term idea. Cable movement and target motion change phase. At 2.442 GHz 1 mm total path change is about 2.93°.
* The moving ring records Tx and Rx at the SAME height. Two independently addressable heights provide extra cross-height paths. Those cannot be synthesized from a single moving ring without additional assumptions. A single plane with isotropic elements has exact z ↔ −z ambiguity in the phase-only model.

## Data contract
Use exp(+jωt) and outward propagation exp(−jkL). Store complex S[pose,frequency,rx,tx] relative to equal real 50 Ω reference impedances, plus XYZ centers, orientations, port reference planes, frequency vector in Hz, pose, target description and calibration identifiers. Keep voltages or power waves before normalization. Track both the antenna feed and VNA connector planes. Record S_empty and S_loaded separately. Subtract complex fields at corresponding poses after normalization. A power difference discards useful phase. Keep a mask for missing or clipped data.

One pose and tone has 1,024 entries, 992 directed transmissions plus 32 reflections. Reciprocity leaves 528 distinct complex entries including the diagonal for a linear reciprocal scene with matching reference planes. Across 81 tones that is 82,944 recorded or 42,768 reciprocal complex values per pose. These are counts, not independent spatial modes. Opposite directions test calibration and provide averaging. Adjacent tones are highly correlated. A 31-height full sweep has 2,571,264 complex values. Orthogonal dual feeds would give 64 physical modes, 4,096 entries or 2,080 reciprocal entries per tone including same-tile cross-feed terms. That requires different hardware.

For linear terminations, compute b = S a. A single active source gives a column. Once S is known, arbitrary simultaneous phased drives are linear combinations of those columns. They can change SNR and illumination under power constraints without creating new noiseless data. With nonideal switched loads, use a = a_src + Γ b and solve (I − SΓ)b = S a_src for the specified switch state. This is especially important when comparing a stable lab S matrix to a switched instrument.

## Hardware acquisition
One ADF4351 supplies the TX tone and coherent LO. BGS13SN8 switches select one driven port, one receive port per eight-element bank, and nominal 50 Ω loads elsewhere. Four receivers sample concurrently. An RFX2401C gain stage and BAT15-099R mixer ring in each branch produce signed baseband. A shared phase switch approximates 0°, 120° and 240°. An ADS131M04 samples four real voltages per phase and the RP2350A controls the scan. Use the actual measured phase/gain model. Three states estimate DC, I and Q, not three independent spatial measurements.

For each tone, each transmitter has eight RX slots plus a voltage monitor slot. The monitor obtains Sii through a calibrated two-voltage ratio. Do not equate either raw tap with reflection. Blank cells are inactive. Full and reciprocal schedules take 288 and 160 slots per tone. Five ADC conversions per phase at 32 kS/s gives optimistic lower acquisition estimates of 10.935 and 6.075 seconds per 81-tone pose. A 31-plane full sweep would take at least about 339 seconds before motion and settling. Test calibration stability over that duration. The unmeasured limitations include LO drive, mixer conversion loss, switch leakage, phase state repeatability and monitor conditioning.

## Experiments included
Run from this directory with Python 3, NumPy and Matplotlib.

    python experiment.py
    python schedule_check.py

The first script regenerates resolution.png, point_widths.csv and ideal_delta.npz. The NPZ contains f_Hz, ports_mm, targets_mm, weights and delta[81,32,32] for two example points at (45,−35,12) and (−45,35,−12) mm with weights 1 and 0.65. This example is separate from the separation sweep in the plot. It represents normalized scattered waves for unit excitation and is not an absolute passive network S matrix. No direct field, geometric spreading, antenna pattern, mutual coupling, attenuation, noise or multiple scattering is included. The second script checks both real hardware schedules against those coefficients and excludes the analog voltage monitor slots. The archived Ring32.py reproduces the earlier single-tone result.

For scalar scatterers at q, use h_i(q) = exp(−jk |q−r_i|). For each source and receiver, the test signal is the sum of weight(q) h_rx(q) h_tx(q). Focus with the conjugated forward model over the selected entries. The reference reconstruction is a matched filter with uniform pair and frequency weights. A narrow point response can have large sidelobes. Compare false peaks across the full field before favoring the reflection-only aperture.

| Selection | Center power FWHM |
|---|---:|
| One transmitter, 31 receivers, 2.442 GHz, x | 43.29 mm |
| All transmissions, same tone, x | 32.39 mm |
| Reflections alone, 81 tones, x | 22.03 mm |
| All transmissions, 81 tones, x | 32.41 mm |
| Full matrix, 81 tones, x | 31.86 mm |
| Full matrix, 81 tones, 31 heights, x | 36.18 mm |
| Full matrix, 81 tones, 31 heights, z | 33.31 mm |

With uniform weighting, elevated viewpoints contribute less horizontal spatial frequency. Try separate axial and transverse weights. For two equal, in-phase points on x at ±d/2, d = 35, 45, 55 mm produces center dips of 0, 0.35 and 4.34 dB respectively. The 55 mm case has maxima near ±31 mm, displaced from ±27.5 mm. This is a useful diagnostic of reconstruction bias, not a universal separation threshold. Repeat with unequal contrast, phase delays and off-center positions.

## Full-wave plan
The openEMS Python starter was syntax checked only. It requires separately installed openEMS and CSXCAD Python bindings. Run each command in its own new solver directory as implemented. Inspect geometry.xml before trusting a result.

    python patch_openems.py
    python patch_openems.py --pair
    python patch_openems.py --pair --tx 2
    python patch_openems.py --pair --sphere

1. Validate one patch. The starter uses PEC planes and a polygon disk, an ideal lumped probe, trial εr 4.3 and tanδ 0.018 approximated at the center frequency. It omits the coax launch, finite copper, holes, mask, frame and cable. Compare resonance, S11, impedance, complex far fields and cross-polarization. Sweep disk diameter, feed radius and dielectric properties. Refine lateral grid, dielectric thickness cells, time limit and boundary clearance independently. The point port must land on a mesh line. Avoid tiny residual cells when changing the grid.
2. Run two facing antennas at the true diameter. The second is rotated 180° about the local vertical. column.npz holds incident and reflected port waves and normalized S_rx[f,rx] for the excited port. Check voltage and current direction, reciprocal S21/S12, and time-domain decay. Use identical meshes for blank and sphere cases. The sphere is PEC, radius 10 mm at the midpoint. The geometry is in a local coordinate frame with propagation along +z. Extract the 81-tone subset from the broader diagnostic sweep. Then add adjacent elements at 11.25° and measure coupling.
3. Build the actual 32-element model only after convergence. Rotate board solids, patterns and feeds together. Cartesian lumped ports do not automatically follow an arbitrary radial direction. Use an axis-aligned local fixture, a properly modeled feed transition, or precomputed embedded patterns and a validated hybrid solver. Benchmark the fine-grid memory and Courant step before meshing the entire volume. A 0.8 m cube at uniform 0.5 mm already has 4.096 billion cells.
4. Excite one broadband pulse per active port with all others terminated. With equal real reference impedances, Sij(f) = b_i(f)/a_j(f). Collect all 32 port outputs at once. Expect 32 runs per arbitrary scene and height, not 1,024 and not 32 × 81. A uniform rotationally symmetric empty ring can use cyclic symmetry after validation. For an invariant blank and 31 distinct loaded poses the direct count is 32 + 31 × 32 = 1,024 runs. Cache only backgrounds whose boundaries and environment are identical. Check reciprocity, passivity of the complete S matrix, reference-plane phase and mesh convergence. Do not enforce passivity on the difference matrix.
5. Increase scene complexity from weak dielectric beads to separated beads, metal cylinders, lossy layered cylinders and a heterogeneous phantom. Use measured or documented dispersive permittivity and conductivity. Track absorption, shadowing, polarization and the direct coupling field explicitly. For a weak-scattering model use embedded complex vector fields from each port and reciprocal field products to build the sensitivity matrix. For strong contrasts validate against independent full-wave runs and iterate the forward model. Avoid using the same mesh and forward approximation for synthetic truth and inversion.
6. Simulate the readout last. Multiply by measured cable transfers on both legs, include switch terminations, additive coherent leakage, source drift, per-state LO gain and phase, analog settling, receiver noise and clipping. Generate synthetic phase-state voltages, then use hardware/VNA32/calibration.py. Compare to the ideal coefficients. Perform open/short/load calibration per reflection port plus isolation and known-through calibration for each transmission path. Keep a held-out standard.
7. For time-domain visualizations preserve the broadband solver incident and outgoing pulses. For stepped-tone hardware synthesize the complex receiver tone as b_i = Sij a_j and its physical voltage using the chosen power-wave normalization. An inverse FFT of the 81 tones gives a periodic band-limited delay response. Zero padding interpolates this response. It adds no bandwidth.

## How to decide whether more measurements help
Map 3D point response and two-target separation versus position and orientation. Report power FWHM, peak and integrated sidelobes, localization bias, and a declared two-peak rule such as a 3 dB valley with bounded peak error. Vary relative phase, contrast and measured SNR. Whiten the sensitivity matrix by the measured error covariance and examine singular values, effective rank and regularized resolution kernels. Use a Fisher bound for position precision with complex amplitude as a nuisance parameter. Keep position precision separate from resolving two unknown objects. Compare fixed total energy and scan time as well as fixed per-sample SNR.

Ablations in priority order are transmission only vs diagonal only vs joint, center tone vs 81 tones, full vs reciprocal, one plane vs translated stack, angular half-step dither, additional cross-height receivers, dual polarization and a wider frequency sweep with a redesigned antenna. Track path loss and leakage along with the gain in independent modes. A decision to fabricate should depend on held-out phantom predictions and a measured single-channel error budget.

## References
- https://docs.openems.de/en/latest/python/openEMS/Tutorials/Simple_Patch_Antenna.html
- https://docs.openems.de/en/latest/python/CSXCAD/CSProperties/CSProperties.html
- https://espargos.net/espargos-one/espargos-one-datasheet.pdf
- https://espargos.net/espargos-one/espargos-one-antenna-datasheet.pdf
- https://espargos.net/docs/combined-arrays.html
- Design sources and component datasheet URLs are inside hardware/VNA32.zip.
