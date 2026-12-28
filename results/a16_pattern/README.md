# A16 single-tile radiation pattern

The local plotter writes **rotate.html** to rotate the two surfaces independently. It is a 5.6 MB self-contained viewer and is not tracked; regenerate it with `python em/hex60/plot_a16_pattern.py`. Hover for angles and total power relative to the strongest sampled direction at that frequency. **pattern.png** is the tracked static preview; the CSV, HDF5, XML and solver logs are retained as provenance.

The 16 × 8 scanner has a PCB radius of about 181 mm. The simulation isolates one tile, with its front facing the bore. The origin is at the center of the active PCB's target-facing surface. Local +Z points toward the scanner axis, +X is tangential along the H feed and +Y is vertical. Theta runs from 0° inward to 180° rearward. Phi runs from +X toward +Y. The angular step is 3°. Each CSV contains the complex spherical components from openEMS and the relative power in dB. Radius is proportional to the magnitude of the total electric field. Colors saturate below −20 dB.

The local openEMS 2.44 GHz run stopped at 25,000 steps. Its last logged energy was −35.05 dB at step 24,681, short of the −40 dB target. Treat the low-band result as preliminary. The 5.80 GHz run reached −41.08 dB at step 15,690. Sphere integration agreed with the two solver directivities within 0.02 dB. This checks plotting and normalization, not physical accuracy. The local Octave HDF5 reader failed after nf2ff wrote the output, so the plotter reads both files directly using h5py.

## Model

Dimensions follow cad/sawaiz_c5_60_desktop.py and cad/sawaiz_c5_60_hr8_pcb.py. All hexagon widths below are across flats.

- The active board is 60 × 1.6 mm with a 58.8 mm ground at −1.2906 mm, a 44/17 mm annular image plane and a 13 mm center patch at 0 mm.
- Two 60/22 mm FR4 carriers, each 0.8 mm thick, support 42/22 mm copper rings at 5.8 and 14.735 mm. The outermost ring is passive.
- The 2.44 GHz run drives the ring at (16, 0) mm. The 5.80 GHz run drives the patch at (3, 0) mm. Each run uses one 50 Ω lumped H feed. The V feeds at (0, 16) and (0, 3) and the unused H feed are terminated in 50 Ω.
- The model uses perfect conductors, nominal FR4 with relative permittivity 4.3 and loss tangent 0.018 at each run frequency, and a 1 mm in-plane mesh near the board. The ground and image plane are idealized sheets. Feed clearances, detailed grounding vias, switches, routing, coils, housing, neighboring tiles and targets are omitted.

The pattern describes angular distribution. Normalizing each band separately hides mismatch and differences in radiated power. Directivity is distinct from realized gain. This is a first mesh, without a mesh convergence study. To predict received IQ inside the scanner, evaluate the complex near fields and include passive neighbors, their actual terminations and the target.

## Reproduction

From the repository root with Octave and openEMS available, adjust the Homebrew paths in a16_pattern.m if needed. Use a fresh build/loc16 directory.

```sh
mkdir -p build/loc16
(cd build/loc16 && octave -q ../../em/hex60/a16_pattern.m)
for band in low high; do
  (cd build/loc16/$band && openEMS geometry.xml --numThreads=4 > solver.log 2>&1 && nf2ff ../../../results/a16_pattern/${band}_nf.xml)
done
python em/hex60/plot_a16_pattern.py
```

The Python plotter needs NumPy 2, h5py, Matplotlib and Plotly. It compares peak directivity from openEMS with independent integration over the sampled sphere. Geometry XML and solver logs accompany the transformed HDF5 files.
