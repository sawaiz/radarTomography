# Two C3s · one-shot IQ verification

## What works

The dedicated **c3-iq-tx** firmware has a serial upload and a bounded C3 DAC trigger. The single-board bench reported DAC completion at the expected duration to within about 1 µs at 40 and 80 MS/s in [842d8ae](https://github.com/sawaiz/radarTomography/commit/842d8ae). This establishes an engine timing indication. Two independent C3s have since confirmed the uploaded waveforms at 40 MS/s in the USB experiment below. The paired pilot series below also confirmed 80 MS/s playback.

The C3 DAC uses the receiver's reserved SRAM. The firmware bypasses the vendor ramp fill and uses the C3 test path, the S3-style trigger edge and candidate signed 10-bit I/Q packing. The experimental TX image is separate from the receiver, rotation and older CW fixture images. No automatic replay, continuous loop or concurrent RX is supported.

## Before connecting a second board

1. Keep the known receiver on **c3-rx**. Stop live capture and any serial monitor. Record its port, then connect the second board with a USB data cable and identify the new port. Recheck port assignments after reconnecting.
2. Use **c3-iq-tx** only for an isolated RF test fixture. It forces the transmit chain on and its RF power is uncalibrated. Use receive-only or ordinary Wi-Fi tests on an open bench with stock chip antennas. The previous CW fixture image and the ESP-NOW rotation image do not implement IQTX.
3. For the wired test, power both boards down before connecting **GND to GND** and **TX GPIO4 to RX GPIO4**. Confirm that GPIO4 is free on both boards. Only TX may drive the trigger. Power each via USB. Do not join the supply rails. The rising edge tells RX to start its local capture. Neither board shares a sample clock or LO with the other.

Build from a clean [patched ESP-SDR checkout](README.md#apply-and-build-on-c3) with the matching ESP-IDF environment active. Set RING to the absolute repository path. The build does not flash devices.

```sh
BENCH_ROLES="c3-rx c3-iq-tx" bash "$RING/firmware/c3_iq_align/build_bench.sh"
```

## From the repository root

Select **Continuous pilot** at 40 MS/s and 51.2 µs in [Chirp Lab](http://127.0.0.1:8765/#chirp). Export the reference JSON. The uploader accepts arbitrary finite normalized I/Q pairs from MICROWAVE_IQ_1 JSON. The C5 binary uses different scaling. Replace the filename and port placeholders below.

```sh
# Offline encoding, then a verified serial upload that automatically disarms.
.venv/bin/python firmware/c3_iq_align/iqtx.py baseband.json
.venv/bin/python firmware/c3_iq_align/iqtx.py baseband.json --port TX_PORT
```

Only after setup in a shielded fixture, use a fresh output directory for each paired attempt.

```sh
.venv/bin/python firmware/c3_iq_align/iqtx.py baseband.json \
  --port TX_PORT --rx-port RX_PORT --gain 30 --peak 64 \
  --out build/iq-pair-001 --play-once
```

The host verifies TX upload CRC, checks the RX identity and ARMCAP capability, sets 2437 MHz, reads back manual gain and waits for ARMED. Failure before arming aborts the upload. IQSYNC pulses GPIO4 for 40 µs before DAC playback. Without an RX port, --play-once issues unsynchronized IQPLAY. A missing reply never initiates an automatic retry. Keep the dashboard stopped while using these ports.

The uploader rounds up to 16-word blocks with 256–8192 words total and limits each component to ±127. A verified upload expires 30 seconds after IQBEGIN and is consumed by one attempt. A one-second cooldown follows each attempt. DAC polling times out after 1.5 ms. The arm timeout is independent. A full receiver buffer is 16,380 words (409.5 or 204.75 µs). The command saves reference.json and tx.bin before the attempt. A successful receiver transfer adds CRC-checked rx.raw and rx.json with timing, gain stability and near-rail sample counts.

## Acceptance checks

* Open rx.raw at the matching sample rate in the C3 receiver. For the pilot look for a burst at +1.25 MHz relative to 2437 MHz. Check for an inverted sideband, a large DC component, missing data, clipping or changed gain. The 40 µs trigger lead is approximate.
* Compare with a receive-only baseline and with a negative-offset reference. A peak that changes sign with the reference is stronger evidence than a single fixed tone. Verify duration and repeat at 80 MS/s.
* Next try a 10 MHz up/down sweep, then widen it. Compare in Chirp Lab with the matching reference. Use repeated stationary captures to measure phase drift. A trigger edge alone does not establish phase coherence.
* The host tests exercise the real command parser with mock registers and a simulated receiver. Run `.venv/bin/python firmware/c3_iq_align/tests/test_iqtx.py`. The wired trigger still needs a hardware timing test.

## USB frame experiment

On Chimera, COM9 transmitted and COM10 and COM11 received through their onboard antennas inside the shielded setup. All three rotation applications were restored, flash-verified and queried successfully afterward. The optional [USB patch](usb-sof.patch) applies **after** esp-sdr-c3-iqalign.patch in the pinned ESP-SDR checkout. Build c3-iq-tx and c3-rx as above. Normal rotation needs neither this patch nor the [USB host](usb_chirp.py).

### Why the first capture missed

The old script started RX and scheduled TX on the same USB frame. RX covered 1,023.75 µs at 16 MS/s. TX waited 400 µs, checked the 12,800-byte upload, switched the front end and checked again. The DAC timer measured only playback. The new receive-only IQPROBE measured **2,577 µs for the two CRC passes alone**. The first recording was already over before playback could start. [Original search](../../docs/console/usb-chirp.json)

I checked Espressif's C3 librftest.a dactrig against the [ZSDR trigger](https://github.com/cyber-murmel/zsdr/blob/85de6c4546d96e401ab9a95046195cf3f227a463/lib/zsdr/src/zsdr_tx.c). The C3 routine writes its own ramp over the upload. We keep the direct register trigger, signed 10-bit components, I low and Q high, and the same gain code. ZSDR is a cross-chip reference. The two tone signs and chirp are the evidence for this C3 path.

### Corrected timing

The host checks IDs and advancing USB counters, verifies 3,200 words and schedules TX 500 frames ahead. TX waits 50 µs after seeing that frame before the checks and setup. RX starts at frame +3 by default. The corrected chirp logged **3,474 µs** from local frame observation to DAC start and **81 µs** to completion. The earlier tone diagnostic reported zero offset because the wait had cleared its target flag. Only the chirp used the corrected timestamp. The frame +2 tone trials showed an elevated background before the requested tone arrived. The front end is enabled during the final CRC, so 80 µs describes the waveform alone. Characterize leakage separately.

The default mode disarms without playback. Only --play-once requests one attempt, with no automatic retry. Use --tone 1.25 or --tone -1.25 for a pilot and omit it for the sweep. The --rx-frame value is specific to this build and hub. Recheck after clock, firmware or topology changes. USB counters do not synchronize sample clocks or local oscillators.

| 2,437 MHz · RX gain 44 | COM10 | COM11 |
|---|---:|---:|
| Original chirp correlation | 0.0964 | 0.0938 |
| New disarmed control | 0.10657 | 0.09926 |
| Frame +3 chirp correlation, peak 24 | 0.83995 | 0.84354 |
| Peak lag from local RX start | 471.1875 µs | 471.375 µs |
| +1.25 MHz at peak 24, strongest FFT bin | +1.234375 MHz | +1.250 MHz |
| −1.25 MHz at peak 96, strongest FFT bin | −1.265625 MHz | −1.250 MHz |

![Received spectra with shared time axis](../../docs/console/usb-aligned.png)

Tone bins use a 64 µs rectangular window stepped by 4 µs, excluding ±200 kHz around DC. The weaker mirror traces may include both TX and RX imbalance. Peak 96 reached 506 counts on COM11. Keep peak 24 for headroom. These codes do not specify radiated power. The [chirp search](../../docs/console/usb-aligned.json) uses normalized amplitude over the whole capture and ±200 kHz in 5 kHz steps. The 187.5 ns lag difference is three local samples and includes trigger skew. It cannot establish distance or phase coherence. The follow-up below measures phase scatter with carrier offset correction.

Reproduce offline with the private capture folders on this workstation.

```sh
.venv/bin/python firmware/c3_iq_align/check_usb_chirp.py build/three-usb/{alignedControl,alignedChirp}
.venv/bin/python firmware/c3_iq_align/plot_usb_iq.py build/three-usb/{alignedControl,tonePlus02,toneMinus02,alignedChirp} docs/console/usb-aligned.png
```

## Paired pilot measurements

One stationary shielded setup on Chimera used COM9 as TX and COM10 and COM11 as RX. We ran a disarmed control at each rate, then 16 rounds alternating which rate went first. Each 80 µs upload contains two identical 40 µs triangular sweeps, each spanning 10 MHz at digital peak 24. RX stayed at 16 MS/s, gain 44. The 80 MS/s case uses 6,400 words, a 450 µs wait and RX frame +6. The two CRC checks took 5,151 µs in the control. DAC starts ranged from 6,370 to 6,379 µs at 80 and 3,397 to 3,467 µs at 40. All three applications were restored and verified afterward.

The [series driver](usb_pairs.py) defaults to a disarmed control. Explicit --play-series enables a finite run with no retries and a two-second pause after each capture. In the [analysis](usb_phase.py), the first pilot supplies integer lag within ±15 µs of the logged start and carrier frequency offset by maximizing correlation with the quantized reference. The second uses that lag plus 640 samples and the predicted phase advance. We subtract the two receivers' wrapped prediction residuals. The largest control correlation was 0.117. All four correlations per active shot exceeded 0.5 and no component reached 511 counts. CRC and upload checks passed.

| TX MS/s | Accepted | Median correlation | Median absolute error | 90th percentile | Median absolute change across separate shots |
|---|---:|---:|---:|---:|---:|
| 40 | 16/16 | 0.860 | 3.04° | 5.91° | 73.64° |
| 80 | 16/16 | 0.931 | 2.59° | 3.89° | 97.43° |

The last column compares first-pilot phases between consecutive shots of the same rate, seconds apart. Each new shot reinitializes the TX path. Receiver carrier offset estimates across both series ranged from −8.38 to −7.28 kHz and +2.30 to +2.67 kHz. A common USB frame clock did not preserve RF phase.

### Calibration and simulated motion

The residuals had a consistent sign, so we explored subtracting a constant per-rate receiver-pair bias. We fitted the circular median around the mean direction on shots 1–8 and scored shots 9–16. This choice was made after inspecting the series. Repeat on a new session before relying on it.

| TX MS/s | Bias | Test median before → after | Corrected RMS | Corrected 90th percentile | Isolated step at ≥90% before → after | 10 mm weak echo before → after |
|---|---:|---:|---:|---:|---:|---:|
| 40 | 3.24° | 2.32° → 1.51° | 1.70° | 2.47° | 4 → 3 mm | 22% → 34% |
| 80 | 2.16° | 2.59° → 0.63° | 0.93° | 1.52° | 2 → 1 mm | 58% → 81% |

Only phase was measured. We injected a phase step on one leg of the pair at both signs using the ideal round-trip scale λ/720 mm per degree with λ in mm. The weak echo adds a moving field at 25% of a stationary direct field over 36 initial phases. Detection requires absolute residual above three times training RMS. Corrected thresholds were 11.19° and 4.26°. Neither rate had a false alarm on the eight test records. Reusing the same eight errors across signs and phases gives no extra independent trials. This models an abrupt change between pilots. A physical 1 mm step in 40 µs would require 25 m/s. Slow tracking needs a reference that survives across shots.

### Positioning budget

Assume one transmitter and M uniformly distributed receivers around a centered, isolated point target. For a small XY displacement the common transmitter path cancels in receiver differences. Center the receiver direction matrix G by subtracting its column means. Under independent equal receiver errors, the single receiver range RMS is λ times the calibrated pair RMS in degrees divided by 360√2. Multiply by √trace((GᵀG)⁻¹) for the radial XY RMS. The ideal ring therefore scales as √(2/M) times the one-way pair range RMS. Pair combinations share receiver errors. See [TDOA geometry](https://www.mathworks.com/help/fusion/ug/object-tracking-using-time-difference-of-arrival.html).

| Total units including TX | 40 MS/s XY RMS | 80 MS/s XY RMS | 80 with hypothetical 1 mm independent position floor |
|---|---:|---:|---:|
| 2 | No differential | No differential | — |
| 3 | One projection | One projection | — |
| 5 | 0.41 mm | 0.22 mm | 1.02 mm |
| 10 | 0.27 mm | 0.15 mm | 1.01 mm |
| 100 | 0.083 mm | 0.045 mm | 1.001 mm |

These are optimistic local displacement projections with known geometry and resolved phase cycles. We measured direct links, not a reflected target. The assumed position floor illustrates an error that does not average down. It was not measured. A single planar ring has no first-order height information at its center. At 2.437 GHz each phase cycle spans 123 mm of path. Recorded inter-receiver lag differences had standard deviations of 312 and 397 ns across static repeats, equivalent to about 93 and 119 m of differential path. These describe local capture skew and estimator scatter, not target ranges. No absolute positioning accuracy follows from this experiment. First validate a known moving reflector against a simultaneous stable reference and independently surveyed anchor locations.

[Per-shot results and injection curves](../../docs/console/usb-phase.json). Recompute from the private captures using the following command.

```sh
.venv/bin/python firmware/c3_iq_align/usb_phase.py build/three-usb/{pairBackground,pairPhase01}
```

## USB-only reference tracking at 80 MS/s

The shielded run kept COM9 as TX, COM10 as sensing RX and COM11 as a fixed direct-path reference. Both receivers listened to the same transmission. The host opened one session and configured frequency and gain once. Each C3 still has its own oscillator. Firmware can recalibrate if the PHY state changes. The reference is exposed to room reflections and has no independent clock connection to the sensing receiver.

**Capture coverage.** FRAME80 records 16,380 words in 204.75 µs. The current patch uses a 140 µs delay for 80 MS/s playback, superseding the earlier 450 µs setting. Each capture contains two 40 µs triangular sweeps. The first shot started 129 µs after the nominal RX frame, outside the usable search window. The other 23 of 24 passed the timing margin, clipping and four correlation checks. The first eight valid records set a fixed pair bias of −3.03° and the other 15 supplied the test set. The earlier series used eight calibration and eight test records.

| Measured quantity | Prior 80 TX / 16 RX | Fixed session 80 TX / 80 RX |
|---|---:|---:|
| Accepted shots | 16/16 | 23/24 |
| Median absolute pair phase change between shots | 97.43° | 92.60° |
| Median prediction error through a USB gap | Unmeasured | 82.32° |
| Inter-receiver lag difference SD | 397 ns | 891 ns |
| Calibrated 40 µs prediction error, median | 0.63° | 1.01° |
| Calibrated 40 µs prediction error, RMS | 0.93° | 1.59° |
| Calibrated 40 µs prediction error, p90 | 1.52° | 2.41° |

**Phase tracking.** The [tracker](reference_track.py) searches at 16 MS/s then refines delay and frequency on the 80 MS/s samples. For each receiver it fits only the first sweep. It removes the fitted carrier and known modulation, then unwraps the receiver difference in 16 successive 5 µs blocks within the burst. The whole second sweep is independently scored against the first prediction. On these same 15 test shots, the sensing receiver alone had 1.68° calibrated median error. Subtracting COM11 reduced it to 1.01°. USB-only tracking can reacquire each burst. It cannot count carrier cycles while the receivers are blind. A stationary path change affecting both sweeps equally can disappear in the subtraction.

**Across shots.** The host unwraps the USB frame counter using elapsed monotonic time and adds measured DAC offsets. For each consecutive valid pair it extrapolates the previous differential frequency to the next first pilot. A rejected capture breaks the chain. Median spacing was 3.57 s. Differential frequency moved from about −9.44 to −10.40 kHz. Holding prediction error under 1° over 3.57 s would require roughly 0.00078 Hz mean frequency error even with perfect timing. The measured median prediction error remained near the 90° expected for random phases. The same saved records produced 82.48° on Chimera versus 82.32° locally. Small differences in numerical frequency fits accumulate over seconds. No phase continuity through the gaps was demonstrated. The 1.53° median change in reacquired residuals compares two local prediction errors and cannot measure slow motion across shots.

**Positioning.** With three boards this experiment provides one differential projection. No target was moved. Using the [same idealized ring assumptions](#positioning-budget) gives the following local change estimates. These do not describe absolute location, long-term tracking or imaging resolution.

| Total boards | Prior ideal XY RMS | New ideal XY RMS |
|---|---:|---:|
| 2 | No differential | No differential |
| 3 | One projection | One projection |
| 5 | 0.224 mm | 0.383 mm |
| 10 | 0.150 mm | 0.256 mm |
| 100 | 0.045 mm | 0.077 mm |

The synthetic isolated step needed for ≥90% detection rose from 1 to 2 mm. The new 1 mm hit rate was 86.7%. A 10 mm step with a 25% echo yielded 82.5% versus 80.9% before. The small test sets and different sessions cannot isolate a sample-rate effect. Keep 16 MS/s RX as the baseline for this 10 MHz waveform. A useful next experiment is a synchronized reference observed by the same receive chain as the moving echo.

### Reproducing the tracker

The [series driver](usb_track.py) uses the patched fixture builds above. Its default is one disarmed control. It takes three ports in TX, sensing and reference order. Explicit --play-series enables at most 32 single attempts with a two-second pause between captures. The incremental processing hook was added after collection and exercised by replaying the files on both machines. It reports reacquisition after readout and does not issue extra transmissions. The boards were restored to verified rotation firmware after capture.

[Aggregate metrics and per-shot phase traces](../../docs/console/usb-track.json) exclude raw IQ and hardware IDs. Recompute from the private captures using

```sh
.venv/bin/python firmware/c3_iq_align/reference_track.py build/three-usb/trackControl build/three-usb/track80a
```
