# Vector inversion and lower-frequency torso tests

The [interactive viewer](compare.html) contains linked 3D maps and cutaways. Download it and open it locally. [Central planes](compare.png) show projected peaks over the same phantom. Density here is an RF attenuation proxy in Np per 100 mm. Change maps show the relative magnitude of a coherent backprojection.

## Findings

All 96 Rust cases finished in about 25 minutes. Each of 32 transmitter positions produced one aligned empty, torso and insert triplet. Review [image correlations](compare.json), [peak locations](rust32.json) and [duration checks](duration.json).

| Method | Envelope r | Interior r | Inner 80% r | Unseen full loss RMSE |
|---|---:|---:|---:|---:|
| Previous 2.4 GHz full HH | .590 | .120 | .138 | 2.307 dB |
| Previous scalar nonlinear | .779 | .184 | .245 | 2.717 dB |
| Vector, separate gains | .775 | .174 | .226 | 2.703 dB |
| 915 MHz full HH | .563 | −.048 | −.119 | — |
| Vector with lower-band prior | .779 | .173 | .223 | 2.705 dB |

The reference for all interior scores is the original 2.44 GHz conductivity volume, so these scores assess similarity to the same anatomical contrast. Envelope r is correlation with the binary evaluation ellipse. The vector map correlates 0.996 with the scalar map. Using the lower band as a prior gives no measurable improvement here. The bright ring in the 915 MHz slices is consistent with the poor interior fit of the straight-ray attenuation model.

Across both receive channels the norm of insert minus torso relative to torso minus empty was −66.26 dB at the lower band and −92.95 dB at the high band. The difference is 26.7 dB relative to scattering. Relative to the empty field it is 21.2 dB. These ratios are simulation contrasts, not SNR. Trimming 19.72 ns to 13.02 ns for comparison with the 13.06 ns high-band run changed the ratio by less than 0.003 dB and left the peak in the same voxel.

The previous short-window HH peak missed by 35.0 mm. Long-window HH and both receive channels missed by 30.1 mm. Adding the vector-fit steering loss reduced the [half-maximum count](change.json) from 731 to 400 voxels without shifting the peak. Lower-band HH missed by 73.2 mm, both channels by 63.6 mm and fused bands by 51.6 mm. All peaks fall outside the sphere. A stronger difference signal may help detect a change while still failing to locate it.

## Experimental controls

Each run covers the same 32 nominal H transmitters on eight levels, with simultaneous H and V recording at the other 255 sites. The detectors are ideal field probes. No device response, phase drift, receiver noise or movement between scans was simulated. Physical antenna and radio performance remain untested.

* **Existing openEMS** — 2.400–2.480 GHz, 13 tones, 4 mm central cells, 1,700 steps. The complementary [early and late windows](../nonlinear/README.md) use the HH empty peak for both receive polarizations. The full-window insert test subtracts the torso-only field from the field with a 30 mm muscle-equivalent sphere in a lung. It uses all 8,160 links.
* **New Rust ems** — 915 MHz center, 450 MHz excitation width, 13 DFT frequencies from 735 to 1,095 MHz, 8 mm central cells, 1,280 steps. The IT’IS 20240604 tissue table uses the [project Cole–Cole calculation](../../../../tomography/focus_torso.py) at 915 MHz. Values are held fixed over the sweep. Thin anatomy and the 30 mm sphere are coarsely sampled. The mesh changes the snapped positions, so each reconstruction uses its own actual coordinates. The solver, mesh, source pulse and bandwidth differ between bands. This experiment cannot isolate carrier frequency as the cause of a difference.
* **Vector inversion** — The electric dipole dyadic Green tensor includes longitudinal terms and H/V projections. The model sums single and double scattering on the coarse support, leaving out self-interaction. The [previous scalar model](../nonlinear/README.md) instead sums repeated interactions. Neither inverse is a full Maxwell material fit. The 13-tone optimization retains the prior early loss, outline and smoothness penalties. Directional finite differences check the gradient. The same 536 transmission and 274 echo links are held out for prediction. Image correlations use all-link refits.
* **Receiver calibration** — A shared complex gain per tone gives held-out H and V relative errors of 0.435 and 1.879. Separate gains give 0.438 and 0.879. A zero field scores 1. The shared fit is dominated by H. Independent gains can suppress V, so the lower V error alone does not establish useful image information. This follow-up uses the same holdout for comparison and needs independent confirmation.
* **Two-band initialization** — Fit the 915 MHz HH loss on its own ray matrix. Smooth it, apply the high-band shadow support, match its L2 norm to the high-band seed and average equally. Use this for initialization and as the prior center in the vector inversion. The held-out run excludes the same receivers and transmitters in both bands.
* **Differential imaging** — Backproject the insert-minus-torso complex measurements with transverse dipole projections, coherent summation over links, then RMS over tones. The weighted test attenuates each steering path using 16 samples of the reconstructed loss and normalizes steering energy. The two-band test combines the two unweighted vector receive maps by root sum of squares after peak normalization. The 10 mm search grid is finer than the density grid. The sphere center enters scoring only. A single injected sphere cannot establish minimum detectable size or two-point resolution.

## Reproduction

Use Python with NumPy, SciPy and Matplotlib. Copy the solver scripts and dependencies from em/torso32 to a dedicated Chimera job directory. Run sub_ring.py there using the existing WSL Rust binary, or set EMS_BIN to an absolute Rust ems binary on Linux. launch_sub.ps1 is the Chimera-specific Task Scheduler wrapper and uses the existing night_ring task's Python executable and principal. Each completed triplet updates rust915/matrix.npz atomically. Run window_sub.py from the same directory after the last triplet. Use a fresh directory if changing the grid, solver, materials or waveform.

From the original night1230 directory run gate_night.py fixed_1700_H32 gated.npz and gate_vertical.py. Put gated.npz, vertical.npz, fixed_1700_H32/matrix_H.npz, rust915/matrix.npz (renamed rust915.npz) and rust915/matched.npz under build/night_final. From the repository root run

```sh
python em/torso32/nonlinear_night.py
python em/torso32/show_nonlinear.py
python em/torso32/vector_night.py
python em/torso32/vector_night.py --split
python em/torso32/vector_night.py --split --sub
python em/torso32/check_change.py
python em/torso32/change_night.py
python em/torso32/change_night.py build/night_final/rust915.npz
python em/torso32/compare_sub.py
python em/torso32/show_vector.py
```

The first eight transmitter pilot is recorded in [rust8.json](rust8.json). The full run supersedes that pilot. The point-source test checks the steering convention in free space. The HH result must reproduce the full archived change volume before the new tests are accepted.

## Targeted openEMS validation

After the Rust screen showed stronger relative contrast, [validate_sub.py](../../../../em/torso32/validate_sub.py) ran only TX128H through all three states on Chimera. It checked byte-identical XML, interpolated the two solvers onto 257 common samples through 19.72 ns and fitted one global complex gain from empty data. [The result](check.json) gives Rust relative complex errors of 0.108% on empty, 0.261% on torso scattering and 7.751% on insert minus torso, across 13 tones and both receive components. The single-site change ratio was −61.52 dB for openEMS and −61.20 dB for Rust. On this site the Rust triplet took 48.4 s and the validation triplet 117.9 s. This checks one site on the same coarse grid. It cannot establish mesh convergence or validate the complete image.

Use Rust for exploration. The next discriminating experiment would repeat a no-change baseline with controlled gain, timing and placement errors to measure false alarms, then vary inclusion depth. Validate promising sites with finer openEMS meshes before treating the relative contrast as a hardware requirement.
