# A16 forearm • nonlinear inversion and coherent illumination

The local build writes `receiver.html`, a self-contained viewer of about 33 MB. It is **not tracked**; regenerate it with `python -m tomography.a16_sweep_report` after the other reports. Use the experiment menu to switch between the two-node chirps and a sliding in-phase group starting at node 48. A slot identifies one device. The receiver menu excludes transmitting devices. The map always uses H transmission for swept illumination. The traces support HH, HV, VH and VV. The slider advances synthesized envelope time, slowed for viewing. Phase origin is arbitrary. All RF levels are relative to synthetic references.

[Cross sections](sections.png) · [Volume scores](comparison.csv) · [Threshold sensitivity](sensitivity.csv) · [Simultaneous receivers](multi/waveforms.png) · [Interference statistics](multi/interference.csv) · [Chirp maps](sweep/chirps.png) · [Sweep metrics](sweep/comparison.csv)

## What the simulation supports

The 16 × 8 synthetic scanner can recover the outer envelope in this simplified setting. The two inclusions are about 28 mm apart at the center. The nonlinear fit indicates some internal contrast, with no reliable two-bone resolution. The new tests reuse the [original experiment](../a16_arm/README.md), its nominal tissue parameters and the previous isolated H antenna patterns. V is still an assumed rotated pattern. These are engineering simulations of an artificial object. They do not measure clinical imaging capability, absolute power or human exposure.

### Sequential three-stage reconstruction

1. Recover transmission using reciprocal links and all four polarization states, with complex least-squares weighting by empty response. Reconstruct the outer volume from magnitudes on the previous 10 mm grid. Resample, smooth and use it to initialize and bound the finer fit. Recompute the same steps on a matched no-bone phantom. No reference labels enter the inverse solver.
2. Fit an effective muscle-equivalent density on a 5 × 5 × 10 mm grid. Use log amplitude and wrapped phase differences between adjacent tones inside each band, without assuming phase alignment across bands. The path matrix uses 96 midpoint samples. Anisotropic smoothness and positivity stabilize the problem. The grid interval is not a resolution measurement.
3. Jointly fit the complex transmitted phasors at all selected tones and the scattered field at the band centers. Recompute optical paths and the two leg fields at each iteration. For each polarization component the single-scattering model has the form G(x) diag(x) G(x)ᵀ, with G(x) containing both phase and loss through the current volume. Fit a complex nuisance gain per band. The 10 mm transverse scattering quadrature is coarse. This is a nonlinear distorted-wave approximation with a single scattering event, not a Maxwell multiple-scattering solution. No new openEMS computation was used.

The transmitted and scattering terms use two separate synthetic archives from the previous test. The second isolates scattering with an unchanged direct path, fit by separable gain calibration. This is an optimistic extra observable. The two archives share modeled noise and drift. A real device records their sum and would need to separate them. The heuristic weights are not likelihood estimates. Linear phase fits ran 60 L-BFGS-B iterations and nonlinear fits 32. Both reached the chosen iteration limits. Analytical gradients passed central finite difference checks. The solver is sensitive to phase wrapping and local optima.

All correlations use the original 10 mm reference and common region. Old transmission scored 0.734 overall and 0.227 inside. New phase and amplitude scored 0.851 and 0.409. Joint inversion scored 0.848 and 0.424. With the scattering term disabled, the nonlinear transmission fit scored 0.846 and 0.407. The largest gain came from the phase and amplitude step. The low band alone scored 0.849 overall for joint inversion, the high band 0.797. Equal performance across these plausible models is not established by one run.

For each of 19 correlated slices from −90 to +90 mm, find all local dips after smoothing. Compare to a surrounding 10–15 mm annulus within the estimated core. Match distinct detections to the two reference centers within 10 mm only after reconstruction. In the control, matching refers to the same hypothetical locations. The any-pair column also counts unrelated false pairs. At 0.10 contrast the dual-band joint solver matched 12 of 38 sites but zero complete pairs. At 0.06 it matched seven complete pairs with zero control pairs. At 0.04 it matched eight with two unrelated control pairs. This exploratory threshold sweep and a single paired null are insufficient to establish reliability. Thresholds, support and tissue contrast have not been independently validated.

### Simultaneous illumination

Run 128 cyclic same-row patterns per feed and tone, using 1, 2, 4 or 8 adjacent TX nodes at equal phase with weights 1/√N. Every other device receives. The same radio port drift remains in noisy channels. The ideal array uses linear superposition, so known single-port Green functions generate all these combinations. The active nodes cannot observe their own echoes. Near-side scatter is a bistatic proxy for backscatter. Through and scattered terms are exposed separately by the simulator only.

In multi/txN.npz the arrays are indexed by tone, starting TX port, RX port, H ports first then V. tx lists the group of each starting device, rx_mask flags valid receivers. The transmitted field includes direct path attenuation and phase, scatter is the re-radiated component, received adds drift and noise. The incoherent denominator sums individual powers with identical total TX power. The interference statistic is 10 log10 of coherent power divided by that denominator, excluding extremely weak denominators below −50 dB relative to empty array mean power. Near and opposite mean within 45° of the group centroid azimuth or its antipode. Side is the remainder. For 8 nodes, near positions may be close to widely separated transmitters.

Compare equal-duration schedules with a complete sequential scan plus one more sweep. Fuse observations by masked least squares, then run all three stages. A repeat sequential scan gave interior r = 0.442, versus 0.438, 0.432 and 0.430 adding 2, 4 and 8 TX sweeps. None matched both sites at 0.10. On 4-TX patterns about 31% of low-band and 24% of high-band usable samples fell more than 6 dB below incoherent power. The patterns move illumination and can reveal cancellations, but do not add independent channel rank to a complete noiseless linear scan. multi/waveforms.csv contains I and Q versus time for two H receivers. Synthesizing equal-amplitude stepped tones creates periodic envelopes, not a time-resolved recording of separate paths.

### Frequency scans

TX 48 and 52 are 90° apart on the fourth row. Re-evaluate the fast forward model at 65 tones from 2.400 to 2.480 GHz and 65 from 5.725 to 5.875 GHz. Both sweeps reproduce the corresponding saved center-tone scattered fields. Material and element pattern parameters stay fixed within each band. The incident field map uses both vector electric fields on a 5 mm slice, with straight-ray phase and attenuation. It shows relative interference, not absolute field strength. Receivers also include scattering.

All five schedules start in phase and split the total power equally. A linear chirp over T = 2 µs uses offsets d B (t/T − 1/2), with d equal to +1, 0 or −1. Integrate the offset to obtain phase. Opposing sweeps give beat magnitude B |2t/T − 1|. The difference goes to zero at the midpoint and reverses sign. Same-direction chirps change wavelength but have no source beat. The known source difference is not a target range. The instantaneous-frequency channel approximation neglects small chirp curvature over the delay spread. A 1 ns complex sampling interval and common coherent reference are hypothetical. This does not demonstrate that the current radios can emit or sample these chirps.

sweep/band0.npz and band1.npz contain complex through, scattered and empty transfer matrices for H48, H52, V48, V52 into every device port, and H illumination maps. Exclude both active devices. ideal_HH files include 126 valid receivers and 2,001 time samples per schedule. The viewer linearly interpolates the transfer functions. Python uses cubic interpolation for the receiver traces. Interference maps in the viewer always use H incident fields. The exported 12-tone group view and 65-tone chirp view use different TX geometry.

The chirp separation test fits smooth degree-five complex channel responses to one HH trace per receiving device, with −50 dB synthetic receiver noise relative to the empty response and no clock errors. Identical chirps have rank 6 of 12. Counter-sweeping chirps have rank 12 of 12 with normalized waveform correlations 0.055 and 0.040. A fixed second source has one coefficient and gives rank 7 of 7. These ranks assume smooth channels. They do not imply recovery of 130 independent complex coefficients from a single instantaneous sample. The test is dominated by the direct path. It does not show the same separation accuracy for weak scattered fields. No chirp-based bone reconstruction was inferred from the two-source scan.

## Reproduction

From the repository root with the prior a16_arm files available, use NumPy, SciPy and Matplotlib.

Bulk arrays in this folder (`arm.npz`, `control.npz`, `extra*.npz`, and the
`multi/`, `null/` and `sweep/` archives) and `receiver.html` are local
regeneration artifacts and are not tracked. The tracked outputs are the
source, static figures and CSV/JSON tables. Several reproduction commands
require the large A16 arm RF archives, so rebuild those first with the
commands in the [A16 arm report](../a16_arm/README.md).

```sh
python -m tomography.a16_bone_data
python -m tomography.a16_bones
python -m tomography.a16_multi_arm
python -m tomography.a16_bone_report
python -m tomography.a16_chirp
python -m tomography.a16_sweep_report
```

The null generator uses the reference only to generate a second RF dataset. The bone-free baseline has an undefined bone-specific dip in null/shadow.csv by construction. comparison.csv evaluates both at the original locations. Intermediate archives in multi/fusedN can be regenerated. The main volumes are arm.npz, control.npz and extraN.npz.
