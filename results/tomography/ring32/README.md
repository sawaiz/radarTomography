# 32-ring cylinder • wave propagation and internal imaging

[Rotate and inspect slices](viewer.html) · [Outside](exterior.png) · [Inside](internal.png) · [Altered anatomy controls](controls.png) · [Frequency and motion](differential.png)

## Findings

The exterior is much easier to recover than the tissue distribution. For 64 sites per ring, three-dimensional ray transmission produced 0.856 voxel intersection over union at a fixed 35% cutoff. A weighted combination produced 0.881. The same-ring wave transmission check produced only 0.366. The last comparison changes both the physics and the available paths. Treat the ray result as optimistic. Reflections mainly outline interfaces and their filled-volume IoU is low. None of the external scores proves internal resolution.

The blind all-link chest fit improved validation residual from 0.332 to 0.278. Its internal permittivity rank correlation was only 0.196. Replacing the lungs, liver, femurs or white matter and re-running the inversion with identical noise and outer prior left the update maps correlated above 0.999. The apparent anatomy in these maps mostly comes from the geometry, prior and inversion artifacts. No organ identification is supported.

## Model and assumptions

The A19 cylinder has a 1.312 m clear bore, 1.345 m antenna circle and 1.729 m vertical span. Rows are staggered with 55.77 mm between horizontal planes. [Coordinates](sites.csv) are in mm and ordered vertically from the bottom, then by azimuth. There are 32 rows of 64 sites. The smaller comparison retains alternate sites per row. [The synthetic body](../../../tomography/ring32.py) uses rounded limbs, a head, chest, abdominal and pelvic volumes, separate bones and marrow, brain tissues, eye regions, airway, lungs, heart, vessels, ribs, spine, liver, kidneys, spleen, digestive and urinary compartments. It is a stylized phantom. It omits detailed anatomy and physiological variability.

[Material properties](materials.csv) use the project's June 2024 [IT’IS/Gabriel dielectric database](https://itis.swiss/virtual-population/tissue-properties/database/dielectric-properties/) and four relaxation terms at each frequency. There are 36 modeled non-air labels plus air. Some labels share an underlying parameter set. The complex relative permittivity convention is εr + i σ/(ωε0) for exp(−iωt). The material file is sufficient for reproduction without the cached source workbook.

- **Transmission only, 3D rays.** A 2.5 mm material raster and 2 mm path samples integrate complex index along all 2,096,128 unordered antenna pairs at 2.437, 5.18 and 5.805 GHz. A nonnegative iterative algebraic inversion uses weighted log loss, a clipped-data lower bound and smoothing. The working pitch is 20 mm. This model ignores bending and multipath. The simple ray experiment uses a known direct path, 0.3% amplitude and 0.3° phase drift and thermal noise. It gives the outer prior.
- **Wave slices.** Each of 32 rings is solved separately at 2.437 GHz on a 2.5 mm grid and 5.18 GHz on a 1.5 mm grid. The scalar frequency-domain equation is (∇² + k₀²ε)Eₛ = −k₀²(ε−1)Eᵢ. A sparse direct factorization with stretched absorbing margins is reused for 64 incident line sources. The complex total fields account for in-plane diffraction, refraction, loss, repeated scattering and coherent interference. Checks include linear residual and reciprocal scattering. These are normalized scalar transfer coefficients. Vector polarization, real antenna feeds, mutual coupling, ring hardware, room clutter, motion between shots and out-of-plane scattering remain unmodeled. This is not a full 3D Maxwell calculation.
- **Reflection only.** Subtract the empty field and focus same-side links separated by 11.25–90° with a phase-only bistatic propagator. No transmission mask enters this display. The separate wave transmission image uses receiver magnitude relative to the direct field with an iterative line inversion. No antenna perfectly isolates transmitted from scattered fields.
- **Fusion.** After normalizing each modality to its 99.8th percentile and clipping at one, compare a 50/50 blend with T × (0.8 + 0.2R) + 0.1W, where T is the 3D transmission estimate, R the reflection map and W the wave transmission estimate. These exploratory weights have not been validated on other body geometries. The [scores](metrics.csv) are sampled on a 10 mm transverse grid at the 32 ring heights. Neither grid spacing is an experimental resolution claim.
- **Acquisition.** The baseline uses 15 dBm per sequential shot and an equivalent 1 ms divided over sites and three tone slots for the noise model. The wave study uses two of the three frequencies. The 32-site wave comparison subsamples the same IQ while its ray model redistributes the dwell. An 8 dB noise figure, independently tracked direct path, 10° residual phase per chain and 0.3% / 0.3° direct drift are assumptions. No working C5 capture and hop timing is claimed.

## Internal controls

[Nonlinear estimates](inverse.csv) use the ray-derived mask, an assumed outer layer and a uniform core, followed by three damped distorted-Born updates with a smooth, illumination-compensated adjoint direction. Angular sectors are opposite (at least 123.75°), local (11.25–90°), and all except self and immediate neighbors. Reciprocal links are withheld together for step selection. This is validation for model fitting, not an independent test of organ recovery. All internal fits share the transmission prior. The [replacement tests](removal.csv) use the same external geometry and replace one structure at a time with a background material. See [reconstructed null comparisons](inverse_null.csv). The [mesh check](mesh.csv) shows successive mesh changes exceed the lung perturbation, despite consistent differences for matched mesh pairs. Absolute small signals must be interpreted cautiously.

## Circular research directions

1. [Experimental DBIM-TwIST study](https://pmc.ncbi.nlm.nih.gov/articles/PMC7038739/) used calibrated multistatic phantom measurements and frequency hopping, including 0.7–1.5 GHz. Try lower-band frequency continuation and a soft outer boundary. The study used a small matching tank and cannot establish performance in this open-air body scanner.
2. [Frequency selection and information loss](https://www.mdpi.com/2075-4418/8/3/52) motivates ranking bands by sensitivity and conditioning. Compare target perturbations with repeat noise and motion, instead of choosing only by free-space wavelength.
3. [3D microwave tomography with anatomical prior information](https://pmc.ncbi.nlm.nih.gov/articles/PMC4808070/) motivates regularized updates of complex permittivity with log magnitude and phase. Use independently measured outer geometry and perturb the assumed shell. Never score an organ inserted as a prior as an independent recovery.
4. [Dynamic near-field thorax measurements](https://pmc.ncbi.nlm.nih.gov/articles/PMC10047846/) motivate change imaging. Small repeatable changes in a known phantom are a better validation target than naming organs from an uncalibrated image.
5. [Hybrid simulation and measurement calibration](https://iris.polito.it/retrieve/e384c433-5abf-d4b2-e053-9f05fe0a1d67/EuCap2021_DR_finalVersion.pdf) and the [Fresnel 3D experimental database](https://www.fresnel.fr/3Ddatabase/) suggest separate validation of port calibration and the inverse code. Use full-vector 3D FDTD or edge-element FEM on a short stack of rings with realistic ports, dispersive materials, matched inactive loads and both polarizations. Compare neighboring-ring channels held out from inversion. Check mesh changes against the target perturbation before scaling up.

## Differential test

[Band sensitivity](band.csv) compares a 30 mm diameter circular perturbation of inflated lung to muscle-equivalent material on ring 23. It represents a cross-section, not a 3D sphere. [Image scores](diff.csv) use the known baseline fields as an optimistic adjoint, without supplying the insertion location to the imager. The test includes a 1 mm translation, a 0.1° and 0.1% reference assumption, and projection of two modeled rigid displacement directions. Blank trials apply the same processing without the target. Small peak errors describe localization with these assumptions, not the ability to resolve two objects. Sub-GHz channels require different RF hardware. No exposure protocol, clinical assessment or human experiment is implied.

## Reproduce locally

Use the repository root with the existing NumPy, SciPy and Matplotlib environment on macOS. The ray library uses the macOS shared-library extension. A fresh run builds intermediate caches in build/ring32. Use a fresh cache after changing geometry or physics.

```sh
export VECLIB_MAXIMUM_THREADS=1 MPLCONFIGDIR=/tmp/ringplot
.venv/bin/python tomography/ring32.py
clang -O3 -dynamiclib tomography/ring32_rays.c -o build/ring32/rays.dylib
for stage in high transmit inverse controls images verify null band robust report evidence; do
  .venv/bin/python "tomography/ring32_${stage}.py" || break
done
```

[Complex wave matrices](ring_iq.npz) have dimensions ring, frequency, transmitter and receiver. The diagonal is excluded from the imaging procedures. [64-site](volume_64.npz) and [32-site](volume_32.npz) volumes are indexed by height, anterior coordinate and lateral coordinate. The viewer and numerical arrays are generated locally.

## Mesh-separated follow-up

[90 trials](robust.csv) use three previously untested locations per frequency and ten matched noise realizations per location. The 1.75 mm forward mesh generates a 30 mm circular lung change with a rigid offset of −0.6 mm laterally and +0.8 mm anteriorly. The reconstruction uses 2.5 mm fields and fits out two linear translation modes. It knows the unchanged background anatomy, including internal boundaries. This is a favorable differential test with the same underlying shape, material model and ideal antenna arrangement. It does not test blind anatomy, different subjects, or deformation from breathing.

| Frequency | Median peak error | 90th percentile | Peak within 15 mm | Median peak relative to matched no-change control |
|---|---:|---:|---:|---:|
| 650 MHz | 6.25 mm | 16.60 mm | 26/30 | +15.10 dB |
| 915 MHz | 20.62 mm | 30.93 mm | 13/30 | +9.53 dB |
| 2.437 GHz | 160.61 mm | 228.54 mm | 0/30 | approximately 0 dB |

The 650 MHz result is a reason to build a reference phantom test. It is not evidence of a 6 mm resolving capability. Test a 500–1,200 MHz sweep, first with a measured empty ring, then a uniform cylinder and then a concealed insert, with randomized no-insert trials. Repeat after changing the shell, cable routing and antenna positions. Require independent no-change data and held-out frequencies before interpreting a bright region.
