# Blind 3D C5 imaging

[Rotate and slice the volumes](viewer.html) · [Four external layouts](blind.png) · [Cylinder](cylinder.png)

## Decision

For a walk-in body outline, the useful measurement in this model is the change in direct transmission across the bore. Keep an empty scan and measure the stability of each link before combining it with reflected IQ. For a remote panel use the low band to disambiguate range and the high band to form the image. The doorway performed best on large range errors with only 5 GHz. The angled and curved layouts had slightly stronger frontal silhouette scores. The simulation does not establish internal anatomy, performance with moving subjects, or hardware accuracy.

## Common conditions

Every acquisition has 100 sequential transmitters, each observed by the other 99 radios, 15 dBm and 1 ms total illumination (31.6 µJ). Dwell is divided across the transmitters and tones. No switching overhead is included. Nine 5 GHz centres are channels 36, 40, 44, 48, 149, 153, 157, 161, 165. Complex spherical spreading, ideal 3 dBi element gains with 6 dB combined losses, 8 dB noise figure, 10° RMS phase error per transmit and receive chain, and a separately tracked residual coupling term follow the [previous study](../wifi_panel/README.md). Coupling has −40 dB power at 64.4 mm with 0.3% RMS amplitude and 0.3° RMS phase changes. Chain errors are stable across tones. Phase referencing across hops is assumed. All acquisitions are synthetic static diffuse scenes, with one body pose. No clipping, antenna pattern, clock drift, polarization diversity or full-wave tissue model. The channel centres represent discrete tones, not Wi-Fi packets.

## External layouts

The flat panel reuses the previous wide randomized site coordinates. The angled panels place each half at 35° and the curved panel uses 0.75 m radius. Both keep the projected X/Y spans with depth centred at the array mean. The doorway has two staggered tracks per jamb and 16 sites across the header. Its 2.1 m vertical span is larger than the panels' 1 m. The comparison holds count and energy fixed, not mounting span. CSV coordinates are in metres, with Y vertical and Z pointing into the scene.

The [solver](../../../tomography/blind3d.py) simulates the same five relief surfaces as the earlier work at 1, 2, 3, 5, 10 and 20 m. The scene depth enters the forward simulation and scoring only. The inverse scans a 3D field about 1.43 × 2.04 m wide and high, from 0.513 to 21.963 m in 5 cm depth steps. It pools the 12 brightest transverse points per plane and selects a range by coherent integration within each channel cluster and power integration across clusters. The fine search uses a 51 × 73 × 25 volume on a 3 cm grid within ±36 cm of that peak. The refined reference range is the maximum of the 30 brightest voxel mean powers per fully coherent plane. This is the estimated location of a dominant return, not an anatomical landmark. The voxel estimator has no silhouette prior. The known outline and simulated reference plane enter evaluation only.

[All 120 tests](blind_trials.csv) include frontal AUC from the grouped maximum projection, dominant plane error, and per-pixel depth errors within the true outline. AUC ignores depth errors and can reward blur. The previous wide randomized panel with supplied depth scored 0.979 and 0.942 at 2 and 5 m. Blind flat projections scored 0.954 and 0.932 with a different grid and normalization. A matched peak can be accurate when surface detail is poor. At 5 m only 43% of true silhouette pixels in the flat reconstruction peaked within 10 cm of their own surface.

[Unseen ranges](holdout.csv) use 24 additional random distances and new scatterer seeds per layout. Wrong ranges about 7.5 m away arise from 20 MHz tone spacing within each group. Flat, angled and curved each missed four of 24 by over 0.5 m. The doorway missed none. The [dual-band diagnostic](dual.csv) adds channels 1, 6 and 11 with the same illumination energy. Each normalized high-band range profile is multiplied by the square root of a normalized coherent low-band profile. No cross-band carrier phase is needed. This coarse-range experiment revisits those 24 scenes plus the five 10 m cases per layout. No error exceeded 14 cm. This is a follow-up on the failure cases, not a second independent validation. The original nine-tone results and failures remain visible in the viewer.

### What depth means

[Point response](depth.csv) uses a 5 mm axial scan and ideal normalized free-space point targets. The fully coherent nine-tone central lobe is near 13 cm wide beyond 2 m, with a strong secondary about 26 cm away. Grouped focusing is less prone to this close alias but broadens the main lobe. The [two-reflector test](pairs.csv) scores equal received amplitudes across 16 phase differences. Both leading peaks in the local search must lie within a quarter of the spacing or 15 cm, whichever is smaller, with a 3 dB valley. The first spacing to pass 75% of phases can be followed by failures. The sustained column requires passing every larger tested spacing through 3 m. These are ideal axial controls, separate from the noisy human cases.

## Full-body cylinder

The [A19 envelope](../../../docs/hex64/A19-working-a16-and-fullbody.md) has a 1.312 m clear bore and a 1.729 m site-height span. The simulation selects 100 of the nominal 64 × 32 mounting positions using a golden-angle progression, rather than operating 2,048 radios. The scanner origin is known. Five unknown body offsets cover −8.3 to +12.1 cm in Z. The inverse searches a 41 × 67 × 35 grid in the bore without those offsets. The body envelope here uses the earlier relief mirrored about its centre with diffuse front and rear scatterers. External panels used only the front surface, so cross-system scores are not strictly comparable.

Direct paths are attenuated by a 100 Np/m field decay and an assumed excess phase constant of five free-space wavenumbers along material chords. Reflected paths include self-shadowing. The empty through-link reference is assumed known. The solver takes the median magnitude ratio across channels, averages reciprocal links, caps negative log amplitude at 2.3, then uses 22 regularized nonnegative simultaneous algebraic reconstruction iterations. This is straight-ray radio tomography. Deep paths tend to saturate and mostly reveal blockage. The 4,950 unique ray positions are reused across frequencies. No refraction, diffraction or internal organs are modeled.

[Cylinder trials](cylinder_trials.csv) compare local pairs under 60° apart in azimuth, blank-subtracted reflections on links retaining over 70% amplitude, transmission, an equal normalized blend and an ideal direct-path removal control. Front and side scores use maximum projections. The top-N overlap column uses true volume size for evaluation only. A size-independent 35%-of-peak cutoff gives mean 3D intersection over union of 0.437. A high volume AUC of 0.992 should not be read as 99% accurate shape. In the [bypass test](bypass.csv) one stationary extra path up to 60% of direct amplitude was present in both scans. This omits scene-dependent multipath. The transmission estimate is optimistic and requires physical validation.

The [ideal cylinder point response](cylinder_psf.csv) has approximately 17 mm axial width at the centre without a body. It is finer than the reconstruction grid and does not predict a usable 17 mm transmission image. [Two absorbing spheres](cylinder_pairs.csv) were reconstructed from analytic chords plus 5% bypass field at 12 random positions per spacing. The two strongest 3D local maxima must each land within 6 cm or 45% of separation, whichever is smaller, with a half-amplitude dip along the connecting line. At 24 cm centre separation all trials passed for both 6 and 12 cm diameter spheres. These are separate objects in air, not inclusions in tissue.

## Reproduce

From the repository root with the existing Python environment, retain the previous Wi-Fi panel cache for the known-plane comparison figure.

```sh
export VECLIB_MAXIMUM_THREADS=1 MPLCONFIGDIR=/tmp/ringplot
for run in blind3d blind_depth blind_holdout blind_dual blind_cylinder cylinder_depth blind_stress blind_score blind_report; do
  .venv/bin/python tomography/$run.py || break
done
```

The viewer contains the first trial for each external range and all five cylinder offsets. Large generated HTML and volume caches are local. The CSV files retain the quantitative results.
