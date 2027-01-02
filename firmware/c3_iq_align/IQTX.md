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

## Same-receiver pilot and frequency-domain tracking

Chimera used a shielded USB-only fixture. COM9 sent two 40 µs up/down sweeps at 80 MS/s with a +6 MHz pilot at 0.4 times the chirp field amplitude before normalization. The combined upload used peak code 24. COM10 and COM11 each recorded 16 MS/s at gain 44. Both observed the pilot and sweeps through the same antenna and receive chain. COM11 also served as a separate reference. There is no independent bypass path.

The pilot spans the entire 80 µs waveform with tapered outer edges. It stops during the USB gaps. The current bounded DAC upload cannot cover the 3.62 s median gap, and the 1.024 ms RX buffer cannot observe that whole interval. The test did not establish continuous RF lock. No loop or automatic retransmission was enabled.

### Hardware and readout

The [series driver](usb_pilot.py) opens one session, configures the receivers once and pauses two seconds between shots. It defaults to a disarmed control. Explicit --play-series requests up to 32 individual shots in the shielded setup. Every fifth shot uses the compact report. The optional [firmware patch](usb-sof.patch) adds PILOTRAW and PILOTMIN. Both select the strongest 72 µs pilot window by adding powers of 4 µs fixed-point complex projections. They return two phases 40 µs apart, block index, power and timing. PILOTRAW appends the CRC-checked IQ. Compact mode reports only the pilot and cannot reproduce the spectral analysis.

All 30 shots returned reports. The disarmed control reported zero integer pilot power on both channels and the lowest active value was 135 in the same units. All 24 raw pairs passed CRC, correlation and clipping checks. Recomputing the integer projections from their raw IQ agreed with the on-device angles within 0.00052°. This checks software agreement on identical samples. It says nothing about RF accuracy. All three original rotation applications were restored and verified.

| Median duration | Result |
|---|---:|
| On-board estimate | 2.91 ms |
| Raw read after TX acknowledgement, 24 shots | 108.94 ms |
| Compact read after TX acknowledgement, 6 shots | 6.33 ms |
| Waveform upload | 840.52 ms |

The 17× readout improvement saves about 103 ms per shot. Remaining costs include the upload, 500 ms scheduling lead and deliberate pause. The read timer starts after the DAC acknowledgement, so processing can overlap it.

### What survives a gap?

The [analysis](pilot_analysis.py) used 18 adjacent raw transitions. Compact shots broke the chain. For each receiver it fitted carrier offset on the first sweep, jointly projected the received samples onto the chirp, pilot and DC, and divided chirp phase by the pilot in the complex domain. The receiver difference removes common TX terms. The exploratory timing correction estimates fractional delay from chirp bins within ±4.4 MHz, excluding the DC neighborhood and the pilot itself, then compensates the 6 MHz phase slope.

| Across captures | Median absolute angle |
|---|---:|
| Receiver-pair phase change | 115.98° |
| Prediction error from previous clock estimate | 85.16° |
| Receiver difference of chirp-to-pilot phase ratios | 46.64° |
| Same ratios after fractional delay correction | 1.68° |
| Frequency-domain curvature change | 14.94° |

![Across-capture phase changes with separate y scales](../../docs/console/usb-pilot.png)

The last two rows measure different signal properties from carrier phase. The frequency-domain method estimates the regularized channel H and compares the phase of H(f+d) H(f−d) conj(H(f))² for d = 1 MHz. It excludes weak reference bins and DC. The score is the median absolute bin change per transition, then the median over transitions. This cancels arbitrary common phase and a linear delay slope. The [synthetic tests](tests/test_pilot_analysis.py) verify this cancellation and show the timing-corrected ratio also suppresses a pure propagation delay. These observables can monitor changes to multipath structure. Neither establishes absolute range or retained carrier cycles. No moving reflector was measured.

### Comparison with earlier runs

The prediction benchmark fits a quantized composite first pilot and predicts the second. It subtracts the median bias from the first eight valid records and scores the remaining 16. The same-receiver ratio separately uses both chirps and their simultaneous pilot. Its calibrated median change was 0.84° on COM10 alone and 0.95° after subtracting COM11. Subtracting the extra receiver did not improve this metric.

| Quantity | Earlier 80 TX / 16 RX | Fixed 80 TX / 80 RX | Pilot 80 TX / 16 RX |
|---|---:|---:|---:|
| Separate-shot raw phase change | 97.43° | 92.60° | 115.98° |
| Clock prediction through gap | Unmeasured | 82.32° | 85.16° |
| Within-burst calibrated median | 0.63° | 1.01° | 0.76° |
| Within-burst calibrated RMS | 0.93° | 1.59° | 1.31° |
| Within-burst calibrated p90 | 1.52° | 2.41° | 2.15° |
| Ideal 5-board XY RMS | 0.224 mm | 0.383 mm | 0.317 mm |
| Ideal 10-board XY RMS | 0.150 mm | 0.256 mm | 0.211 mm |
| Ideal 100-board XY RMS | 0.045 mm | 0.077 mm | 0.064 mm |
| Simulated isolated step at ≥90% detection | 1 mm | 2 mm | 2 mm |
| Simulated 10 mm step with 25% echo | 80.9% | 82.5% | 70.6% |

All XY rows use the [ideal centered ring model](#positioning-budget) and the within-burst prediction RMS. Two boards have no receiver difference and three yield only one projection. The new isolated 1 mm hit rate was 40.6%. The simulation injects phase after estimation, so shared-path cancellation may make actual performance worse. These are separate sessions with different sample counts, waveform energy distributions and clock conditions. For short-term displacement, the earlier 80 TX / 16 RX run remains the better baseline.

[Summary and individual measurements](../../docs/console/usb-pilot.json). To regenerate locally from private captures, run

```sh
.venv/bin/python firmware/c3_iq_align/pilot_analysis.py build/three-usb/pilotControl build/three-usb/pilotMix01 --plot docs/console/usb-pilot.png
```

## Cached four-shot batches

**Use batches for faster sampling of channel changes.** The previous individual pilot captures gave smaller within-burst phase errors. Neither mode preserved carrier lock between shots.

The [batch host](usb_batch.py) uses one USB session on Chimera. COM9 transmitted at 80 MS/s and COM10 and COM11 received at 16 MS/s, gain 44. The waveform is the same 2.437 GHz, peak-24 pilot and chirp pair as above. The previous report used 30 shots including six compact reports. The batch comparison includes both phase reports and IQ from every shot.

1. Upload 6,400 words once per batch. The [firmware](usb-sof.patch) accepts only the verified pilot CRC 7aa71391 for scheduled playback. Every trigger rechecks SRAM. The upload expires after 30 seconds and the batch consumes it.
2. Arm both receivers before requesting transmission. The boards count 1,050 USB frames between shots, handling rollover at 2,048 and preserving the one-second TX cooldown. The receiver targets frame +6. A missed window or failed trigger stops the batch. No automatic replay.
3. Each receiver captures 16,380 words and buffers pilot phases plus 2,048 full-precision IQ words per shot around the strongest 72 µs pilot window. Four crops use 32 KiB. Readout starts after the last scheduled capture. The host checks frame order, record count and IQ CRCs. Only the IQ payload is CRC protected on return.

Eight crops required 64 KiB of contiguous free RAM and failed to allocate on the disarmed bench. The host therefore limits requests to four. The initial timing trial placed some cached DAC starts before RX opened. We excluded that trial and increased only the batch wait from 140 to 520 µs. Corrected starts were 6,339–6,502 µs after TX frame observation.

### Results and limitations

Two corrected sessions each used four batches of four. All 32 shots returned both IQ windows. One sensing channel failed the waveform correlation check despite a strong pilot. This is a reason to retain IQ for validation. No replacement was transmitted. Eight disarmed receiver windows passed CRC checks. The three rotation applications were restored and verified afterward.

| Metric | Individual pilot shots | Cached batches |
|---|---:|---:|
| Typical spacing inside a sequence | 3.620 s | 1.050 s |
| Capture rate | 0.277/s | 0.842/s |
| Upload cost per shot | 841 ms median | 214 ms mean |
| Median absolute raw pair phase change | 115.98° | 91.33° |
| Median clock prediction error across gaps | 85.16° | 91.35° |
| Median absolute change in timing-corrected ratio | 1.68° | 1.25° |
| Median spectral curvature change | 14.94° | 14.95° |
| Calibrated 40 µs prediction error, median | 0.76° | 1.39° |
| Calibrated 40 µs prediction error, RMS | 1.31° | 1.64° |
| Ideal 5 / 10 / 100 board XY RMS in mm | 0.317 / 0.211 / 0.064 | 0.395 / 0.263 / 0.079 |

Prior rate uses 29 intervals between 30 host timestamps. Batch rate uses 32 shots divided by 38.018 s from first upload through last readout summed across the two sessions, excluding time between sessions. The first-to-last timestamp rates were 0.857/s and 0.859/s. Within each batch the nominal cadence is 0.952/s. Accepted throughput including overhead was 0.815/s. The gain includes replacing the earlier two-second host pause with the device schedule, so it cannot be attributed solely to caching.

The [analysis](batch_analysis.py) pools 28 adjacent valid transitions, with no interpolation through a rejected record or between sessions. The first eight valid records in each session calibrate the within-burst bias. The 15 remaining records supply the pooled errors. Median clock prediction errors by session were 125° and 77°. This spread gives little evidence of a reliable improvement. As before, timing correction suppresses physical delay changes too. XY values apply only to the [idealized local displacement model](#positioning-budget). With three boards there is one differential projection. No target was moved or positioned.

### Reproduction

The patched bench builds are required. The driver defaults to a disarmed four-shot control. In the isolated fixture, --play-series enables a bounded active series and --batches 4 selects the tested session length. The [saved analysis](../../docs/console/usb-batch.json) excludes hardware identifiers and private IQ. Recompute locally with

```sh
.venv/bin/python firmware/c3_iq_align/batch_analysis.py build/three-usb/{batchControl02,batchRun02,batchRun03}
```

### Relevance of the multiband SDR

[kbeckmann/esp32-multiband-sdr](https://github.com/kbeckmann/esp32-multiband-sdr#bandwidth-and-sweeping) alternates ESP32-C6 receive buffers and reduces 16 MS/s IQ to a continuous 100 kS/s stream. Its [radio_bank implementation](https://github.com/kbeckmann/esp32-multiband-sdr/blob/main/src/firmware/main/radio.c) preserves the write position through a bank change. This suggests a C3 feasibility test using a known pilot and explicit sample-loss checks at every bank boundary. A narrow pilot stream could complement triggered broadband records. It cannot carry the full 10 MHz sweep. The current C3 firmware reserves one 64 KiB capture bank. C6 bank selection, harmonic reception and phase continuity have not been verified on these boards. Continuous tracking would also require an observable reference during the TX gaps.

## Alternating SRAM halves on the C3

**Keep the single-half mode for routine operation.** The C3 can change the write destination during one acquisition. The CPU could only recover data after the radio released the whole memory block. The experiment tracked pilot phase at 4 µs intervals within each burst. There is still a blind interval between bursts.

### Physical memory experiment

The optional [bank patch](usb-banks.patch) applies after [usb-sof.patch](usb-sof.patch) in the patched ESP-SDR checkout. It changes the diagnostic C3 receiver. The transmitter uses the existing 80 MS/s batch build. The [batch driver](usb_batch.py) uses the original receiver path unless --banks is set. Its default remains disarmed.

The linker guard and heap reservation protect one 128 KiB block beginning at 0x3fca0000. Only its 64 KiB half selector changes. No other ownership block is selected. BANKTEST marks both halves before one bounded 16,380-sample capture. The receiver requests a switch every 32 µs, starting in the upper half. After stopping the engine, it rejects any missing or double-written position, checks for 31 transitions and combines the halves in sample order. The receiver reports exact switch indices for each retained IQ crop. Every active comparison used the edge-logging build. A later receive-only build added BANKREAD to test CPU visibility.

During BANKREAD the upper half records while the CPU reads 16 known markers in the lower half after 100 µs. Across three trials per receiver the CPU matched **0/96** markers during capture and **96/96** after ownership returned. All six BANKTEST captures passed. This directly tests the assumption behind using the inactive half for real-time processing. The [C6 design](https://github.com/kbeckmann/esp32-multiband-sdr/blob/main/src/firmware/main/radio.c) needs separately accessible banks for that pipeline. The other C3 blocks in this build contain code or heap. [Marker results](../../docs/console/usb-bank-probe.json)

### Comparison on Chimera

The USB-only setup kept COM9 on 80 MS/s TX and COM10 and COM11 on 16 MS/s RX at gain 44. The waveform, four-shot cache, period and digital peak stayed the same. One initial disarmed batch and one initial active batch failed USB CRC and were discarded. The host now drains serial data in blocks and requests a larger receive queue on Windows. Three consecutive disarmed batches and both subsequent active series passed. The measured rates exclude failed development attempts.

| Quantity | Earlier cached runs | Current single half | Alternating halves |
|---|---:|---:|---:|
| Accepted shots | 31/32 | 16/16 | 16/16 |
| End-to-end shots/s | 0.842 | 0.855 | 0.854 |
| Median shot spacing | 1.050 s | 1.050 s | 1.050 s |
| Median absolute carrier phase change | 91.33° | 80.37° | 97.88° |
| Clock prediction error across gaps | 91.35° | 89.30° | 89.17° |
| Timing-corrected ratio change | 1.25° | 0.81° | 2.17° |
| Calibrated 40 µs prediction error, median | 1.39° | 0.73° | 0.89° |
| Calibrated 40 µs prediction error, RMS | 1.64° | 1.17° | 1.22° |
| Ideal 5-board XY RMS | 0.395 mm | 0.283 mm | 0.294 mm |
| Ideal 10-board XY RMS | 0.263 mm | 0.189 mm | 0.196 mm |
| Ideal 100-board XY RMS | 0.079 mm | 0.057 mm | 0.059 mm |

The 16 alternating shots preceded the 16 single-half shots. Each series calibrated on eight records and scored eight. Differences between short runs cannot establish a hardware improvement. The cadence remains limited by the scheduled 1,050 ms interval and upload and readout overhead. The measured carrier prediction errors remain close to the 90° expected for random phases. The corrected ratio suppresses genuine propagation delay. It cannot provide absolute range.

The [analysis](bank_analysis.py) removes each first-sweep frequency estimate and fits the known chirp, 6 MHz pilot and DC jointly in each nonoverlapping 4 µs block. It unwraps pilot phase only inside the 80 µs waveform. Across both receivers, 992 SRAM transitions occurred during active capture. Of those, 79 had a full 4 µs pilot block on each side inside the waveform. The median absolute step was 1.28°, p95 was 5.58° and the maximum was 13.11°. For 89 nominal comparison boundaries in the single-half series the corresponding values were 1.43°, 5.09° and 6.63°. A one-sample discontinuity would shift a 6 MHz pilot at 16 MS/s by 135°. No such step was seen. This test cannot exclude every possible loss, including whole-cycle slips. The [tests](tests/test_banks.py) check synthetic ±135° discontinuities and USB framing.

The [position estimates](#positioning-budget) use within-burst RMS and ideal geometry. Three boards measure one differential projection. No physical target was positioned. Injecting hypothetical isolated phase steps gave ≥90% detection at 2 mm in alternating mode and 1 mm in the matched single-half run. At 10 mm with a 25% echo the corresponding simulated rates were 73% and 82%. All three rotation images were restored and verified after testing.

[Per-shot phase tracks, edge measurements and control data](../../docs/console/usb-banks.json). To repeat the analysis from the local private captures, run

```sh
.venv/bin/python firmware/c3_iq_align/bank_analysis.py build/three-usb/{bankNoise04,singleMode01,bankAlt02}
```

## Minimal dual-bank C3 receiver

The [minimal ESP-SDR receiver](minimal/receiver.c) omits Wi-Fi networking, the spectrum workspace and UART. It retains RF test initialization, native USB Serial/JTAG, fixed 2437 MHz operation and manual gain 44 for the trials. The 201,488-byte endurance app had 20,532 bytes of free heap after testing. Keep this experimental image separate from rotation firmware.

### Memory and continuous reception

The application, heap and stacks fit below 0x3fca0000. The lower 64 KiB of each of two physical blocks starts at 0x3fca0000 and 0x3fcc0000. Owner bits 2 and 4 (mask values) select them one at a time. The first block's upper half holds crops between acquisitions. The second block's upper half stays unused by the receiver. The initial reservation extended into ROM-reserved memory and failed at boot. Ending it at 0x3fcdf060 fixed the conflict on this IDF revision. Recheck the linker guard, ROM reservation and stack address before porting.

Three paired receive-only trials on Chimera gave six 1.200001 s records. Each recorded 1,171 write-counter wraps, 1,172 ownership switches, no late switches and 75,008 nonzero, non-marker live reads. The estimated rate was 15.99997–15.99998 MS/s against the local timer. All 192 known markers were readable with the other block active. A subsequent short circular capture passed on both boards after every trial. [Receiver counters](../../docs/console/usb-dual-probe.json)

STREAM? keeps the capture engine enabled, permits interrupts while the first block records and samples 64 released words per handoff. These counters cannot certify every IQ sample or establish phase through silence. The test discards the stream locally. A full stream at four bytes per sample would require 64 MB/s per board. For a sustained tracker, accumulate complex pilot sums and sample indices on the C3, queue summaries for USB and flag gaps or lost lock. A stable observable reference or periodic reacquisition is still required.

### Three-board comparison

One TX and two receivers used only USB for control and frame scheduling. The existing 80 MS/s transmitter played the same 80 µs paired waveform with a 6 MHz pilot, peak code 24 and CRC 7aa71391. The silent control had maximum pilot power 6 in eight RX windows. All 32 active shots passed. The two 16-shot sessions each used eight shots for bias calibration and eight for scoring. The previous runs used one session per mode.

| Metric | Single half | Alternating halves | Two physical blocks |
|---|---:|---:|---:|
| RX window | 1.025 ms | 1.025 ms | 4.061 ms |
| Accepted shots/s | 0.855 | 0.854 | 0.854 |
| Median absolute 40 µs prediction error | 0.73° | 0.89° | 1.21° |
| RMS 40 µs prediction error | 1.17° | 1.22° | 2.34° |
| Median absolute carrier prediction error between shots | 89.30° | 89.17° | 75.67° |
| Ideal ten-board local XY RMS | 0.189 mm | 0.196 mm | 0.378 mm |

DUALRX starts three USB frames before the nominal receiver frame. It makes four switches and three wraps per acquisition, retaining 15,800 samples of the final revolution for pilot detection and padding the end with zeros. Reported IQ lags are relative to that revolution, 72 µs after the nominal frame. Only the 2,048-word crop is returned. The marker check found no holes in the retained portions of 64 receiver windows. Of 256 switches, 48 had a full 4 µs pilot block on each side. The absolute phase step after frequency correction was 1.97° median, 6.08° p95 and 7.54° maximum. There was no observed 135° single-sample jump. The test cannot exclude whole-cycle losses.

Within-burst medians varied from 2.21° to 0.84° between runs. Keep single-half acquisition as the default. Neither speed nor phase improved reliably. The 1,050 ms schedule and roughly 202 ms upload per shot still determine throughput. The endurance trials ran separately with no pilot. The 75.67° residual is too large for reliable coherent combination. Three radios measure one differential path and cannot determine 2D coordinates here. The [position budget](#positioning-budget) extrapolates from within-burst noise under ideal geometry. No target displacement or absolute accuracy was measured.

[Dual results and phase tracks](../../docs/console/usb-dual.json) · [Earlier controls](../../docs/console/usb-banks.json)

### Reproduction

Use the [pinned checkout](README.md) with ESP-DSP initialized and apply the IQ alignment, USB SOF and USB banks patches in order. With ESP-IDF 25fe69f946311abdaf9ad56591f25fedbc20ac98 active, run [minimal/build.sh](minimal/build.sh) from that checkout. It copies the patched sources into a fresh directory, substitutes the receiver and builds without flashing. The active trial used the 200,880-byte version before the receive-only STREAM? command was added. The final image passed the endurance and short receive checks. Keep the existing c3-iq-tx build separate.

From the project root with minimal RX on the two receivers, run the first command for receive-only diagnostics. The second requires a fixture TX and defaults to disarmed. The active sessions used separate output paths and explicit --play-series --batches 4 on the shielded bench. The third command reprocesses the private captures.

```sh
python firmware/c3_iq_align/dual_probe.py --ports COM10 COM11
python firmware/c3_iq_align/usb_batch.py --ports COM9 COM10 COM11 --dual --output dualControl
python firmware/c3_iq_align/bank_analysis.py --dual dualControl dualRun01 dualRun02
```

All three original rotation applications were restored, flash-verified and checked for readiness.

## Continuous on-device pilot tracking

Two ESP32-C3 Super Minis ran the [tracker](minimal/receiver.c) during eight four-shot batches on Chimera. A third C3 sent the existing 80 µs paired chirp with a 6 MHz pilot on 2437 MHz, CRC 7aa71391, 80 MS/s and peak code 24. Both receivers used 16 MS/s, gain 44 and stock clocks. Scheduling and readout used native USB only. The boards stayed stationary. The original rotation images were restored and verified on all three devices.

### What stayed continuous

TRACKRX starts RX once per batch. A 13,440-sample section takes 840 µs, so exactly 1,250 sections fit each nominal 1.05 s gap. The CPU reads the released physical bank as the next fills. Markers locate the excess words at each switch. The receiver carries those words into the next section and rejects overruns. All 16 active receiver batches processed 3,751 sections apiece, about 3.151 s per batch. Maximum carry was 116 of 512 words. The longest measured section processing time was 642 µs. Counter and marker checks cannot certify every sample.

The receiver searches every section for the strongest 18 consecutive 4 µs pilot projections using every fourth sample. This first pass aliases other frequencies into the pilot bin. A power-only prototype flagged 18 events during a silent trial. The tested firmware rechecks candidates with all samples at 16 MS/s and requires sufficient pilot power and positive adjacent-block correlation. It unwraps phase within a detection and discards lock between detections. No phase is invented through silence. The tracker evaluates at most one candidate per section, so an arbitrary signal crossing a boundary can be missed. The scheduled waveforms sit inside sections.

Each receiver returns 18 phase values and a 2,048-sample IQ excerpt per scheduled event after the batch. Other sections contribute diagnostic counts. A prototype held the interrupt lock too long and triggered the watchdog. The tested version allows interrupts when bank A is active, with watchdog settings unchanged. The RX application was 204,336 bytes, SHA-256 `59ecccc647ee72798df25bc37b9054984b34b31319f1c394640c7310ce0286c3`.

### Measurements

All 64 scheduled receiver detections passed across 32 shots. There were zero additional locks in 59,952 other active-run sections and zero locks in 7,502 disarmed sections. Recomputing the full-rate fixed-point phase from saved IQ agreed with the on-board phase to within 0.056° across the 1,152 reported active blocks. This measures software agreement only.

| Metric | Single half | Dual burst | Continuous RX with IQ fit | Continuous RX with phase reports alone |
|---|---:|---:|---:|---:|
| Accepted shots/s | 0.855 | 0.854 | 0.854 | Same captures |
| Calibrated 40 µs median absolute error | 0.73° | 1.21° | 0.83° | 3.72° |
| Calibrated 40 µs RMS error | 1.17° | 2.34° | 1.23° | 5.10° |
| Across-shot median absolute prediction error | 89.30° | 75.67° | 87.75° | 96.55° |
| Ideal 10-board local XY RMS | 0.189 mm | 0.378 mm | 0.197 mm | 0.822 mm |

The full-IQ comparison uses the [same estimator](pilot_analysis.py) as the prior runs. It fits carrier offset to the first chirp and predicts the second. The [phase-only analysis](track_analysis.py) fits a straight line to the first eight reported phases and predicts the corresponding eight phases 40 µs later. Both methods subtract the median bias from the first eight shots of each 16-shot session and score the remaining eight. The two full-IQ session medians were 1.30° and 0.71°. A small difference from the single-half baseline is inconclusive.

The full-IQ across-shot metric covers 30 transitions. The 24 within-batch transitions alone also gave 87.75° median. The phase-only extrapolation uses each board's sample count and detected pilot shift on those 24 transitions. Neither method maintained coherent phase through silence. The original 1.05 s spacing and 202 ms average upload overhead per shot still set throughput. A reference observable during the gap would be needed to test an uninterrupted phase lock.

Three boards provide one differential view. Absolute position was unobservable. Under the [ideal geometry assumptions](#positioning-budget) the full-IQ 5/10/100-board local XY projections are 0.296/0.197/0.059 mm RMS. These extrapolate short-term noise and exclude drift across captures. Keep the IQ excerpts for precision work. The phase summaries are useful for fast detection and lock diagnostics.

### Repeat the test

Build the minimal receiver using the [dual-bank instructions](#minimal-dual-bank-c3-receiver). Use the same separate IQ TX build. The first command below is disarmed. The two shielded active sessions used separate output directories and explicit --play-series --batches 4. Each run keeps raw IQ and hardware identifiers private. [Published counters, phase traces and comparisons](../../docs/console/usb-continuous-pilot.json) omit those identifiers.

```sh
python firmware/c3_iq_align/usb_batch.py --ports COM9 COM10 COM11 --track --output trackQuiet01
python firmware/c3_iq_align/track_analysis.py trackQuiet01 trackRun01 trackRun02
```
