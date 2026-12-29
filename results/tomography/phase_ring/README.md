# Cylindrical focusing and the 2.4 GHz overnight experiment

## Inspect the Chimera run

**Partial snapshot, 29 December at 10:23 Chimera time.** [First 24 of 128 triplets](chimera_partial.csv) cover 12 TX positions in H and V. All 72 completed solves passed the numeric −30 dB decay check. Across 312 frequency rows, median insert change relative to torso scattering was −62.08 dB. The 13 bins within a pulse are correlated. This measures simulated contrast, with no noise model or localization result. The snapshot stays fixed as the queue advances. Use the commands below for current results.

Windows task `RadarTomography-Ring24-1229` started 29 December 2026 at 08:23:56 on Chimera. It runs independently of the laptop. From the Mac, use

```sh
ssh chimera 'cd radarTomography\ring24_overnight_1229 && type progress.json'
ssh chimera 'cd radarTomography\ring24_overnight_1229 && python analyze_overnight.py'
scp chimera:radarTomography/ring24_overnight_1229/overnight.csv .
```

[Analyzer](../../../em/torso32/analyze_overnight.py) accepts a local copy of the experiment directory as an optional argument. It skips unfinished triplets and rewrites overnight.csv. Check overnight.log for errors and the final completion message. Only if stopped prematurely, restart with Windows PowerShell `Start-ScheduledTask -TaskName RadarTomography-Ring24-1229`. The [driver](../../../em/torso32/overnight.py) skips completed files. Keep this experiment in its own directory because cache names omit the frequency grid and geometry version.

* 32 × 8 cylinder, 64 distributed transmit positions × H/V × three scenes = 384 openEMS solves. Each reads both components at the other 255 positions. A single broadband pulse centered at 2.44 GHz yields 13 correlated samples from 2.400 to 2.480 GHz. These samples share a finite time window.
* Each runs/low_128H_torso/field.npz style file holds time_s, field, f_GHz, iq, tx, pol, rx, nodes_mm and elapsed. IQ axes are frequency, receiver and receive polarization. The sources and field probes are idealized. These data omit feeds, radio errors and antenna coupling. The simplified chest uses a 4 mm interior mesh and fixed low-band dielectric properties.
* Compare torso, insert (30 mm muscle-equivalent sphere centered at 79, 12, 0 mm in lung) and empty, with identical TX, RX and grids. Compute 20 log10 of the norm of insert minus torso divided by the norm of torso minus empty. Peak RX maximizes the two-component change. Use blank repeats and finer meshes before interpreting a change as detectable.
* First TX 128 H took 124 + 121 + 45 seconds. The median per-frequency change was −32.51 dB relative to torso scattering. Extrapolation gives 10.3 hours at this speed. This is one column, with no reconstruction yet. The initial task's progress.json checks for a literal decay message missing from this build. Inspect final energy in run.log or use the updated repository analyzer for the −30 dB check. First torso reached −40.71 dB at 680 of 1700 steps.

## Four views at 2.437 GHz

[Compare wavefronts](wavefronts.png) · [Empty baseline](view_1_128H.png) · [Same TX with torso](view_2_128H.png) · [Oblique TX](view_3_124V.png) · [Elevated TX](view_4_216H.png)

The cylinder and unwrapped grids use the 24-set [Chimera snapshot](detector_snapshot.npz). Each colored dot represents a simulated field probe with two components. Color encodes 20 log10 of the H/V vector magnitude divided by RMS magnitude over the matched empty array. The image grid indexes 32 sites around each ring and eight rows from bottom to top. Odd rows are physically staggered. The cutaway shows the model at z = 0, with the upper half hidden. All torso views use the unmodified chest.

The following amplitude differences compare each detector with its **own** empty baseline in the same frequency bin. A change includes coherent interference, diffraction and propagation around the phantom. It does not directly measure attenuation through a specific organ.

| Drive | What to look for | Detector comparison |
|---|---|---|
| 128 H empty | Basic source pattern and falloff | Reference |
| 128 H torso | Shadow across the chest | RX 144 opposite the source falls 9.1 dB |
| 124 V torso | Off-axis null and uneven illumination | RX 172 falls 31.5 dB |
| 216 H torso | Asymmetry across heights | RX 231 falls 23.4 dB while RX 219 rises 6.5 dB |

Chimera stored probes only. The field maps come from four separate local openEMS repeats with the same excitation, 3D mesh and torso definition, recording two frequency-domain sections in place of the probes. The repeats cap at 1200 steps and must reach −30 dB energy decay before plotting. Different solver versions or stopping steps can cause small differences. These are forward simulations with ideal sources. The phantom outlines come from the input geometry. No anatomical reconstruction or insert detection is claimed.

The wavefront comparison uses the real component along each drive at a common phasor angle. The detailed cards show the three-component electric field magnitude instead. Both use the empty 128 H central magnitude as a common reference. Color limits clip strong peaks. A projected star can lie away from the slice plane. The vertical sections have independent horizontal and vertical display scales.

To refresh data, run `detector_snapshot.py` beside `analyze_overnight.py` in the remote run folder and copy the NPZ here. Keys are TX ID and polarization. The fields array contains empty, torso minus empty, and insert minus torso, in that order, followed by frequency, receiver ID order excluding TX, and H/V. From the repository root, run `.venv/bin/python em/torso32/field_sections.py` with openEMS on PATH, followed by `.venv/bin/python em/torso32/detector_views.py` with NumPy, h5py and Matplotlib.

## Lower-frequency tests

![Phase conjugation and change fields](focus.png)

[Algorithm trials](algorithm.csv) use 32 transmitters and 32 receivers in a 2D heterogeneous Helmholtz slice. Each frequency tests four 30 mm changes with eight error draws each, a 1 mm translation and gain/phase drift. Projecting out channel errors and translation improved median localization from 24.9 to 5.6 mm at 512 MHz and 36.6 to 2.3 mm at 650 MHz. At 915 MHz rank-one processing did better than projection alone (4.1 vs 25.1 mm). The tests assume a known reference anatomy. Localization of a single change does not establish two-object resolution. Normalized rank-one maps cannot measure absolute detectability.

[3D vector Maxwell results](focus.csv) use a synthetic full-height heterogeneous body, frequency-specific lossy media and ideal ports. The virtual target probe gives the exact transfer vector. Its conjugate maximizes that target component under unit squared drive norm. With calibrated sequential measurements, multiply the complex receiver-by-transmitter matrix by the weights for each desired focus. Physical simultaneous illumination also requires synchronized, phase-controlled transmitters. Unknown tissue complicates computing the weights.

| Frequency | 512 ports, half-target power widths X / Y / Z | Strongest sampled tissue field above target |
|---|---|---:|
| 256 MHz | 205 / open / 242 mm | 15.6 dB |
| 512 MHz | 103 / open / 222 mm | 7.9 dB |

Open means no closed interval within the sampled window. These are through-target cuts on a 12.5 mm mesh. Doubling 256 to 512 sites barely changed widths. Redistributing over 32 rows and adding three nulls did not isolate the target. At 10 mm mesh the 512 MHz cuts changed to 152 / 48 / 209 mm. Sampling position and tissue boundaries changed, so exact widths remain uncertain.

[Echo test](echo.csv) splits 512 sites equally between TX and RX. At 512 MHz the change was −78.3 dB relative to total field, 24.3 dB below the median residual from 0.1% gain and 0.1° phase errors alone. This differs from the overnight scattering denominator. Improve reference stability before increasing element count.

## Hardware and breast imaging lessons

The [A16 coils](../../../docs/hex64/A16-ideal-c5-unit.md) have roughly 592 and 871 mm of trace before feeds. Distributed modes, mutual coupling, the ground plane and loading make length alone unreliable. No sub-GHz band is verified. Start with an isolated split-loop coupon, switchable segments and matching networks. Disconnect the magnetic driver and pickup amplifier during RF operation. Sweep 200–1000 MHz with a VNA, measuring match, isolation and calibrated through response with and without a phantom. Prioritize 512 and 650 MHz, then 915 and 256 MHz. The [C5](https://documentation.espressif.com/esp32-c5_datasheet_en.pdf) has no sub-GHz Wi-Fi radio. An [AD9361](https://www.analog.com/en/products/ad9361.html) front end covers the sweep in steps with suitable filters, matching, switching and a coherent reference monitor.

[Dartmouth tomography](https://pmc.ncbi.nlm.nih.gov/articles/PMC3774049/) uses close multi-plane sampling. [Breast tomography measurements](https://pmc.ncbi.nlm.nih.gov/articles/PMC1832118/) use a glycerin-water coupling medium and 500–1700 MHz sampling. [MARIA radar](https://pmc.ncbi.nlm.nih.gov/articles/PMC4951628/) illustrates clutter suppression with rotated measurements. Test a smaller phantom fixture, empty and uniform references, a measured coupling medium, offset angles and low-to-high inversion initialized by the exterior. Recharacterize the antenna under load. These simulations establish no clinical capability.

## Reproduce on macOS from repository root

Use NumPy, SciPy, Matplotlib and Apple clang. Raw arrays are included. Run the final line alone to regenerate report tables and figure.

```sh
mkdir -p build/phase_ring
clang -O3 -ffast-math -dynamiclib tomography/phase_yee.c -o build/phase_ring/yee.dylib
export VECLIB_MAXIMUM_THREADS=1
.venv/bin/python tomography/phase_ring.py
.venv/bin/python tomography/phase_scan.py
for f in .256 .512; do
  .venv/bin/python tomography/phase3.py "$f" 12.5 512-pc 256-pc 512-split 512-air 512-return 512-noisy 512-blank
done
RING_FULL=yes .venv/bin/python tomography/phase3.py .512 12.5 512-pc 256-pc 512-nulls
.venv/bin/python tomography/phase3.py .512 10 512-pc
.venv/bin/python tomography/phase_report.py
```
