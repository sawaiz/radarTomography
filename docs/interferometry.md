# Frequency sweeps, beats and harmonics

**Use angular diversity for imaging and calibrated frequency phase for delay.** A frequency sweep and a two-tone beat can measure the same propagation phase difference. A second harmonic requires a different experiment.

![Simulated swept phase and beat power](../results/interferometry.png)

## Stepped frequency

For a single path of total length L, take H(f) = A exp(−j2π f L/c). If A has constant phase and system delay has been removed, multiplying H at the upper tone by the conjugate of H at the lower tone gives a phase of −2π Δf L/c modulo 2π. Unwrap the sweep and fit slope with a free intercept. Multiply the slope by −c/(2π) for total distance. Divide by two for the range to a monostatic reflector. A bistatic measurement instead constrains the sum of two distances.

| Feature | Value for this simulation |
|---|---:|
| Tone spacing | 1 MHz |
| Number of frequencies | 81 |
| Total-path periodicity at that spacing | 299.79 m |
| Monostatic range periodicity | 149.90 m |
| 80 MHz span, nominal monostatic resolution | 1.87 m |
| Phase change from 1 mm total path at 2.44 GHz | 2.93° |
| Phase change from 1 mm total path at 80 MHz difference | 0.096° |

An individual carrier is sensitive to small changes but wraps every wavelength. The sweep helps remove wraps and estimate delay. A single isolated delay can be estimated to a fraction of the conventional range resolution. Many delay components inside one range cell interfere. Fitting one slope to their sum generally gives a biased apparent path.

### Experiment on Chimera

Run `python channels.py restore` then `python interferometry.py`. The simulation fits a 0.8 m direct path with 5,000 deterministic trials. Each measurement has independent 1° RMS Gaussian phase noise. The changing phase at each retune is uniform over a full circle. In the pilot case a simultaneous known 0.5 m reference sees exactly the same random phase plus its own noise.

| Phase across retunes | RMS path error |
|---|---:|
| Coherent, unknown constant phase allowed | 3.96 mm |
| Independent retune phase | 10.61 m |
| Pilot canceling the common phase | 5.55 mm |

The last row assumes a reference channel the single switched C3 does not provide by itself. A sequential pilot works only if the unknown phase is stable between measurements. The link between opposite horizontal feeds in the simulated 800 mm ring gives apparent paths of 0.79952 m empty, 0.79958 m loaded and 0.82574 m after complex subtraction. The last response contains two beads. None of these fitted slopes locates both beads individually.

## Two simultaneous tones

For complex baseband samples z = a₁ exp(j2π f₁t) + a₂ exp(j2π f₂t), the power |z|² contains a sinusoid at f₂−f₁. Its complex positive-frequency coefficient is a₂ conj(a₁). A shared receiver phase cancels exactly, including a common rotation through the capture. In the test, 200 samples at 40 MS/s cover five periods of a 1 MHz beat. Its phase for 0.8 m is −0.961°. A 1 ns timestamp error shifts the beat by 0.36° and mimics 300 mm of total path. A smaller beat is easier to sample but less sensitive to length. The beat frequency alone cannot determine distance for two fixed tones.

If two different transmitters produce the tones, the phase contains f₂ L₂ − f₁ L₁ and the unknown relative transmit phase. One common reference receiver recording the same pair can help cancel that offset if the clocks and captures are aligned. A swept chirp mixed with its own delayed copy is a different measurement, whose beat frequency depends on delay and chirp slope.

## Harmonics

A linear board and a linear scatterer cannot generate a new frequency. A second-harmonic receiver would cover 4.80–4.96 GHz and a third-harmonic receiver 7.20–7.44 GHz. The [C3 radio](https://documentation.espressif.com/esp32-c3_datasheet_en.pdf) does not cover these bands. A nonlinear tag, junction or transmitter can generate harmonics. Source leakage, switch nonlinearity and mixer distortion can look like targets, so compare a terminated input, blank scene, linear reflector and known nonlinear tag before imaging. See [harmonic radar transponders](https://onlinelibrary.wiley.com/doi/10.1155/2015/565734).

First try two phase-locked tones within one capture passband, with an attenuated cable path and a known delay step. Verify gain, clipping, timing, frequency offset, phase continuity and repeatability over resets and retunes. Measure a held-out cable before trusting a multi-path scene. [ESP-SDR](https://github.com/ESPARGOS/esp-sdr) documents receive capture. It does not supply a coherent two-tone transmitter. The current openEMS runs are linear and no harmonic receiver performance is claimed.
