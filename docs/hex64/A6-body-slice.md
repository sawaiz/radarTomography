# A6 — torso slice with tissue dielectric values and empty-reference multi-capture processing

Status: **completed synthetic 2-D test; not a patient scan and not a full-wave result.** The target is an anatomy-like torso slice with published tissue dielectric properties at 2.44 GHz. Eight paired empty/loaded captures were generated to test null correction, reference-based denoising and the limits of the single 48-node layer.

> **Geometry note:** this test uses the historical **A1b 48-node layer**; it is not the selected C5 16-node desktop ring. See [A12](A12-c5-desktop.md) and [A11](A11-sawaiz-prototype.md).

> **Frequency-plan note:** the 81-tone, 1 MHz grid is a synthetic ideal. ESPARGOS/ESP-SDR frequency agility is channel- or tune-step-based and requires re-calibration; see [A7](A7-frequency-sweep.md).

![Stylised torso tissue compartments and dielectric maps](../../results/tomography/a1b_body_2d/body_phantom.png)

## Slice and dielectric model

The slice is a **320 mm wide × 220 mm deep stylised torso** inside the 400 mm diameter target region. It contains skin, subcutaneous fat, chest-wall muscle, two lungs, heart muscle, blood in the heart/aorta/IVC, eight ribs, a vertebral body and a sternum. Positive `y` is anterior. The geometry is an anatomical model, **not a segmented clinical image**.

The dielectric values are from the IT'IS Foundation Tissue Properties Database, which uses the Gabriel dispersion model. They were evaluated at 2.44 GHz from the database's four-pole Cole-Cole parameters:

| Tissue | εr at 2.44 GHz | σ_eff (S/m) | Approx. εr contrast vs air |
|---|---:|---:|---:|
| Skin | 38.018 | 1.459 | 37.0 |
| Fat | 10.824 | 0.267 | 9.8 |
| Muscle | 52.742 | 1.732 | 51.7 |
| Lung | 20.484 | 0.801 | 19.5 |
| Heart muscle | 54.835 | 2.248 | 53.8 |
| Blood | 58.280 | 2.536 | 57.3 |
| Bone, cortical | 11.387 | 0.392 | 10.4 |
| Bone, cancellous | 18.560 | 0.802 | 17.6 |

The forward model uses `ε = εr + i σ_eff/(ω ε0)` with an `exp(-iωt)` convention, so the contrast per pixel is `χ = (εr - 1) + i σ_eff/(ω ε0)`. Air is εr = 1, σ = 0. The values are held at their 2.44 GHz values across 2.400–2.480 GHz; tissue dispersion inside that narrow band is not modelled. The source is [IT'IS dielectric properties](https://itis.swiss/virtual-population/tissue-properties/database/dielectric-properties/) and the underlying [Gabriel 1996 compilation](https://itis.swiss/virtual-population/tissue-properties/overview/). The extracted table is [tissue_properties_2440MHz.csv](../../results/tomography/a1b_body_2d/tissue_properties_2440MHz.csv).

The fat entry is the IT'IS **Fat (average infiltrated)** row. The database also lists **Fat (Not Infiltrated)** at εr = 5.281, σ = 0.104 S/m; that would give lower contrast and a more Born-compatible object. This test deliberately uses the higher, more challenging 10.824 value.

**Important:** tissue contrast is 10–57 in relative permittivity, not the 0.15 contrast of the A5 phantom. A linearised Born model does not include multiple scattering or tissue attenuation along the path. This test is therefore a geometry/data-processing stress test, not a physically predictive body image.

## Acquisition

The geometry is the same one A1b layer used in A5: 48 nodes on the 457.7 mm ring, 81 tones over 2.400–2.480 GHz, all 48 × 47 ordered TX/RX pairs. The new acquisition model provides **eight paired captures**:

- Each capture contains one empty scan and one loaded scan.
- Receiver noise: independent complex Gaussian noise on both fields at **20 dB SNR** relative to the RMS scattered field. The per-capture noise sigma is 0.1716 (scattered field RMS 1.716).
- Static per-port calibration error: amplitude standard deviation 0.5 %, phase standard deviation 0.5°, shared by all captures and both empty/loaded fields.
- Per-capture common drift: complex scalar per frequency with amplitude standard deviation 2 % and phase standard deviation 2°, applied to both empty and loaded data of that capture.
- Seeds: calibration 20261229, drift 20261230, receiver noise 20261228.

All eight empty and eight loaded fields are saved as `[capture, frequency, TX, RX]` arrays in [measurements.npz](../../results/tomography/a1b_body_2d/measurements.npz) (complex64). The ideal fine-grid scattered field is saved as `scatter_ideal`.

## Empty-reference processing and denoising

1. **Null correction:** subtract the empty field from the loaded field. For the single-capture case this is `L0 - E0`; for the eight-capture case, mean empty is subtracted from mean loaded. This removes the direct coupling and leaves the object scattering.
2. **Reference-based denoising:** coherently average the repeated empty and loaded fields. Independent receiver noise falls as `1/√N`; the 20 dB per-capture SNR becomes roughly 29 dB for a fully averaged field.
3. **Empty noise estimate:** residuals of the repeated empty captures around their mean estimate the receiver noise. The estimate is **0.1700**, versus the true per-capture sigma **0.1716**.
4. **Drift correction:** an empty-based fit estimates each capture's relative complex drift against the mean empty and divides it out. At eight captures this gave a negligible/non-improving data error (5.349 % vs 5.342 %), so the reported reconstruction uses plain coherent averaging. The corrected arrays and estimate are retained in the data for comparison.

Relative RMS error against the noiseless fine-grid scattered field:

| Processing | Error |
|---|---:|
| Single loaded field only (still contains the direct term; not a scattering dataset) | 11.10 % |
| Single capture, own-empty nulled | 14.69 % |
| Two-capture empty-multicapture average | 10.45 % |
| Four-capture average | 7.44 % |
| **Eight-capture average, empty-nulled** | **5.34 %** |
| Eight-capture, relative drift corrected | 5.35 % |
| Noiseless reference | 0.00 % |

The single-loaded 11.1 % figure is not directly comparable: it still contains the direct field. Removing the per-capture empty adds a second independent noise draw, raising the single-capture scattering error to 14.7 %, while removing the coherent direct coupling. The high-contrast body has a scattered RMS (1.716) that is much larger than the empty direct coupling (0.047); for weaker targets the nulling step is more important relative to the scattered signal. Multi-capture averaging then cuts the error from 14.7 % to 5.3 %.

## Reconstruction

The inverse reconstructs two real maps, `Δεr` and `κ = σ/(ω0 ε0)`, using the linearised Born model on a 5 mm grid. The 2.5 mm truth data are generated on a separate fine grid. The regulariser is joint isotropic TV on the two normalised contrast channels (`Δεr/50`, `κ/20`), with `λ = 1e-5`, `δ = 0.02`, and L-BFGS-B for 200 iterations. The 30 mm-block metrics average both maps into 6 × 6 blocks, close to the 32.2 mm single-layer PSF FWHM.

![Torso reconstructions from single-capture, eight-capture and noiseless data](../../results/tomography/a1b_body_2d/reconstruction_comparison.png)

| Case | Raw εr NRMSE | Raw σ NRMSE | 30 mm-block εr NRMSE | 30 mm-block σ NRMSE |
|---|---:|---:|---:|---:|
| Single capture, empty-nulled | 42.01 % | 47.73 % | 10.04 % | 14.45 % |
| **Eight captures, empty-nulled** | **39.49 %** | **41.69 %** | **8.76 %** | **11.23 %** |
| Noiseless reference | 39.19 % | 40.15 % | 8.34 % | 9.63 % |

At 30 mm resolution the torso support, heart/mediastinum region and smoothed organ layout agree more closely than the raw 5 mm maps suggest:

![Resolution-matched torso comparison in 30 mm blocks](../../results/tomography/a1b_body_2d/resolution_matched.png)

The raw 5 mm NRMSE is dominated by unresolved anatomy rather than noise: even the noiseless reference has ~39–40 % raw error from the single-layer resolution limit, yet the 30 mm-block error is ~8–10 %. The eight-capture reconstruction is close to the noiseless reference and clearly better than a single capture. The torso support is recovered with IoU 0.912 at εr > 2; the heart/mediastinum high-permittivity region and the low-permittivity lung regions are visible, but skin, fat, ribs and the fine organ boundaries are below the resolution of a 48-node layer at 2.4 GHz.

![Depth profiles through the torso reconstruction](../../results/tomography/a1b_body_2d/profiles.png)

## Multiple captures and anti-aliasing

The test took eight captures, but their role is **noise averaging, not anti-aliasing**:

- Repeating the same 81-tone scan yields the same 48 azimuth samples and the same 81 frequency samples. It cannot create new spatial or frequency samples.
- The 48-node ring pitch is **59.87 mm**; the free-space half-wavelength is 62.46 mm at 2.400 GHz and 60.44 mm at 2.480 GHz. The measurement surface is already sampled near or slightly above the air Nyquist limit for this geometry.
- The 1 MHz tone step gives a range-unambiguous distance of **149.9 m**, far greater than the 0.4 m body region, so range aliasing from the tone grid is not the issue.
- The scalar single-layer in-plane PSF is **32.2 mm FWHM**. That, and the missing high-spatial-frequency information, set the resolution. Additional identical captures do not change it.

To improve anti-aliasing/resolution one needs **new spatial samples**: a denser or multi-row ring, more independent apertures, or mechanical rotation/translation. The full A1b design has 23 rows, which is the next 3-D test. A higher band or more bandwidth would also change the available k-space, but would require different RF hardware and greater tissue loss.

The eight-capture noise improvement is shown in [multicapture_denoising.png](../../results/tomography/a1b_body_2d/multicapture_denoising.png):

![Data error versus capture count and reconstruction error](../../results/tomography/a1b_body_2d/multicapture_denoising.png)

## Limits

- Linearised scalar Born; no multiple scattering, finite tissue attenuation, housing, patch coupling, multipath or 3-D field.
- Stylised 2-D torso geometry, not a real segmented human CT; tissue values at 2.44 GHz from the IT'IS/Gabriel database, held constant over the band.
- Single 48-node layer; the raw map cannot resolve thin skin/fat, ribs or fine organ boundaries. This is a resolution limit, not only a noise limit.
- Repeated captures are useful for denoising but are not an anti-alias strategy.
- Empty-reference denoising removes direct coupling and receiver noise; it does not remove model error or multiple-scattering bias.

## Reproduce and files

```sh
.venv/bin/python -m tomography.run_a1b_body_2d --out results/tomography/a1b_body_2d
.venv/bin/python -m tomography.check_body
```

Outputs are in [results/tomography/a1b_body_2d](../../results/tomography/a1b_body_2d):

| File | Contents |
|---|---|
| [body_phantom.npz](../../results/tomography/a1b_body_2d/body_phantom.npz) | Fine/coarse tissue labels, εr, σ, contrast maps, support and masks |
| [measurements.npz](../../results/tomography/a1b_body_2d/measurements.npz) | All 8 empty + 8 loaded captures `(8, 81, 48, 48)`, ideal scatter, calibration, drift, single/multi/drift-corrected nulled data, noise estimate |
| [reconstruction.npz](../../results/tomography/a1b_body_2d/reconstruction.npz) | True and reconstructed εr/σ maps for single, eight-capture and ideal cases |
| [summary.json](../../results/tomography/a1b_body_2d/summary.json) | Acquisition, processing, anti-alias assessment, metrics, timings and settings |
| [tissue_properties_2440MHz.csv](../../results/tomography/a1b_body_2d/tissue_properties_2440MHz.csv) | Extracted IT'IS/Gabriel tissue values |
| [channels.csv](../../results/tomography/a1b_body_2d/channels.csv), [frequencies.csv](../../results/tomography/a1b_body_2d/frequencies.csv) | All ordered pair and tone indexes |
| `.png` files | Phantom, reconstructions, profiles and multi-capture denoising figures |

The run takes about 95–105 s locally, including the 2.5 mm forward data generation and three 200-iteration 5 mm reconstructions.
