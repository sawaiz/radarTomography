# 3D exterior electric field from simulated receivers

[Offline viewer](viewer.html) · [Complex field volumes](volume.npz) · [Held-out receivers](holdout.csv) · [Independent sections](sections.csv) · [Input snapshot](../detector_snapshot.npz)

Download the HTML and open it locally. Drag to orbit. Toggle any of the three orthogonal planes, move the cuts and switch between vector magnitude and the instantaneous component along the drive at an adjustable phase. Receiver dots always represent H/V magnitude. With the signed field, blue and red denote opposite signs. The star is the drive location. The viewer uses compressed display values. Use the NPZ for numerical work.

![Three 3D estimates and one independent slice comparison](comparison.png)

## Blender cutaways

[Editable oblique scene](oblique.blend) · [Blender generator](../../../../blender/receiver_cutaway.py)

| Empty reference, TX 128 H | Loaded, TX 128 H |
|---|---|
| ![Empty](cutaway_0_128H.png) | ![Side](cutaway_1_128H.png) |
| **Oblique, TX 124 V** | **Elevated, TX 216 H** |
| ![Oblique](cutaway_2_124V.png) | ![Elevated](cutaway_3_216H.png) |

The red and blue translucent surfaces are the +0.52 and −0.52 levels of the real field component along the drive at one phase, normalized by that case’s empty H/V receiver RMS. A marching tetrahedra extraction uses the full 3D grid and skips cells touching excluded regions. The camera-side upper portion of the surfaces is removed to expose the phantom. The front support rails are omitted and foreground detector markers reduced in size. All 255 receiver positions and the yellow TX marker use the snapped simulation coordinates. Dot color in Blender marks role only.

The cutaway anatomy comes from selected input material boundaries of the simplified openEMS torso. Its translucent skin and stepped internal shapes are illustrative and excluded from the field fit. The base and rails provide orientation. These surfaces show phase structure, not rays, power contours, tissue boundaries inferred from data or a time sequence.

Rebuild from the repository root with Blender 5 and the committed datasets. The script uses macOS Arial and Arial Bold for labels. On other systems substitute local font paths. The editable scene is saved for case 2. Use the other case numbers to regenerate the remaining images.

```sh
for case_id in 0 1 2 3; do
  blender -b --python-exit-code 1 -P blender/receiver_cutaway.py -- "$case_id"
done
```

## What enters the fit

The calculation uses one frequency bin, 2.437 GHz, from the first 24 complete Chimera triplets. It uses TX 128 H, 124 V and 216 H and their empty references, with complex tangential H and vertical V electric-field components at 255 positions each. The four views include an empty run for TX 128 H. The air model uses the snapped array coordinates, source orientation and a rough exterior ellipse with 160 and 110 mm semi-axes. No internal tissue properties, insert data or openEMS field sections enter the fit.

1. Fit the empty data with an outgoing vector electric dipole Green function using the positive-time phasor convention. Account for half-cell offsets of the ideal sources. Estimate one complex gain and a wavenumber over 0.98–1.035 times the free-space value per transmitter to allow for grid dispersion.
2. Subtract the complex empty readings from the torso readings. Represent this scattered field by equivalent three-axis electric dipoles on a 40 mm lattice inside 82% of the elliptical radius, from −180 to +180 mm height. Project into each detector's two-component basis. Solve the complex ridge regression with penalty 0.05 times the mean diagonal of the measurement Gram matrix. The fitted currents are an equivalent representation of the exterior radiation.
3. Evaluate the incident plus scattered vector everywhere on the 69 × 69 × 39 grid in 10 mm steps. Use only points within 345 mm of the axis, at least 65 mm from the TX and, for loaded cases, outside 108% of the elliptical radius. Interior extrapolation would give the artificial source field. The data cannot uniquely determine internal tissue fields, organ boundaries or a dielectric map.
4. The array `fields[case,x,y,z,component]` holds complex XYZ components in the probe DFT convention. Coordinates are millimetres, exclusions are NaN, and the case order is 128 H empty, 128 H loaded, 124 V loaded and 216 H loaded. Magnitude plots use the matched empty H/V RMS for normalization. The model assumes ideal sources and noiseless simulated probes. Grid spacing does not establish spatial resolution.

## Checks and limits

For the [holdout test](holdout.csv), remove both receive components and both empty and torso measurements at 51 sites before fitting. A site is held out when (angular index + 3 × row) modulo 5 equals zero. Relative error is the Euclidean norm of the complex prediction residual divided by the norm of the corresponding reference. The direct-only baseline is the fitted empty field evaluated against the loaded data.

| Drive | Direct-only total error | Reconstructed total error | Scattered field alone |
|---|---:|---:|---:|
| 128 H | 27.7% | 12.7% | 27.1% |
| 124 V | 36.2% | 16.4% | 30.0% |
| 216 H | 39.0% | 15.3% | 20.1% |

The displayed volumes are refitted on all 255 receivers. The [section check](sections.csv) separately compares these estimates against two orthogonal field planes per case from [local openEMS repeats](../README.md#four-views-at-2437-ghz). The check linearly interpolates those fields to the model grid, dividing the positive-frequency output by two to match the probe DFT. No per-plane amplitude or phase correction is fitted. Across the six loaded slices, complex relative errors range from 6.6% to 14.7%. Median absolute magnitude errors span 0.29–0.93 dB. Strong direct paths dominate the norm. The oblique case misses parts of the deep shadow by over 6 dB. These tests share the same simulation geometry and do not establish performance on hardware or on all voxels.

## Reproduce

Run from the repository root with NumPy, SciPy, h5py and Matplotlib. The reconstruction only needs the committed detector snapshot. The comparison and report additionally need the four local openEMS repeats in build/torso_sections. Use the same frequency and probe selection to compare with these results.

```sh
.venv/bin/python em/torso32/reconstruct_field.py
.venv/bin/python em/torso32/field_sections.py
.venv/bin/python em/torso32/check_volume.py
.venv/bin/python em/torso32/volume_report.py
```
