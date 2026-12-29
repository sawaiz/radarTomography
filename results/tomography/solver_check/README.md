# Chimera solver and timing checks

The [measured comparison](chimera.json) uses the existing TX128H empty, torso and insert models at 2.437 GHz. The Windows host was also running the overnight queue. Jobs overlapped and included different file I/O, so these wall times are indicative. For a second baseline see the [earlier Mac measurements](summary.json), which used a different time alignment.

| Solver | Empty s | Torso s | Insert s | Torso scatter error | Insert difference error |
|---|---:|---:|---:|---:|---:|
| Windows openEMS, four threads | 86.1 | 199.5 | 236.5 | reference | reference |
| [ems 0.0.18](https://docs.rs/ems/0.0.18/ems/) on WSL, four threads | 50.8 | 74.5 | 80.7 | 0.33% | 21.55% |
| [LightSim 0.1.3](https://github.com/su3co/lightsim) on RTX 3070 Vulkan | 5.5 | 4.3 | 5.3 | 7.99% | 136.41% |

Use Rust ems for exploration. LightSim can quickly show large changes. Validate weak differences with fixed-duration openEMS and longer, finer runs before inferring internal contrast. Each solver used its own empty response to fit **one complex scalar** across all 255 receivers. The fit stays fixed across all states. Relative error is the complex vector norm of the discrepancy divided by the openEMS norm. Scatter means torso minus empty. Insert difference means insert minus torso. On openEMS that difference was −91.03 dB relative to scattering.

The two CPU solvers use identical XML, 900 steps, 3,069,495 grid points and an axial HDF5 dump. The LightSim translation uses 3,006,424 cells, 910 steps for comparable physical time, different source and field sampling conventions, and no axial dump. The [comparison](../../../em/torso32/compare_probes.py) interpolates detector fields onto 225 common time samples ending at 6.933 ns. It cannot distinguish numerical error from differences in the solver inputs. For reproduction, generate the XML in a fresh workspace with benchmark_rust.py, use EMS_BIN to select the Rust executable with XML and HDF5 enabled, and set LIGHTSIM_DEVICE=vulkan:0 for benchmark_light.py. Run compare_probes.py from the project root. All three scripts are in em/torso32.

## Overnight correction

The [87-triplet snapshot](overnight_87.csv) contains 1,131 transmitter, polarization and frequency rows. The recorded adaptive time histories have different lengths. Comparing their raw Fourier coefficients can generate false contrast. Truncating each triplet to the same physical samples gave a median of −129.24 dB. TX128H at 2.437 GHz changed from −32.51 dB to −106.54 dB when restricted to the same first 152 samples. This result and the longer fixed-duration run disagree substantially. Treat neither as converged. A short window can discard the very late arrivals we are trying to measure.

Run `python em/torso32/analyze_overnight.py ROOT` to regenerate overnight_matched.csv from ROOT/runs without overwriting the original report. The common length is per triplet. For a coherent image across transmitters prefer a fixed duration across the entire matrix. The decay flag describes the original logs, not the truncated waveforms.

## Timing experiment

The [direct IQ test](direct_iq.json) uses a 500 ps delay change. At 30 dB SNR the 90th percentile absolute error was 80 ps for a single path and 651 ps after the phase of a quarter-amplitude echo shifted by 0.45 rad. The biased case often got the sign wrong. Higher SNR did not fix that error. Preserve the complex response for inversion, including paths where timing alone fails.

The [six-method screen](timing_screen.json) compares localization of one isolated point on a 2 mm grid using 48 directed links, 16 nodes and 13 frequencies. At 50 ps independent timing noise, median position error was 3.40 mm for time only, 1.69 mm for amplitude plus phase, and 1.46 mm with time and frequency slope added. At 500 ps there was little added value from timing. This optimistic simulation assumes a known amplitude scale, coherent reference and single propagation path. It cannot establish tissue resolution or separability of two targets. If timing comes from the same IQ as phase, the errors can be correlated and these independent weights need replacement by a measured covariance.
