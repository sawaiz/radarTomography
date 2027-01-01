# Chirp Lab

Open [Chirp Lab](http://127.0.0.1:8765/#chirp) with the [local server](README.md) or select Chirp Lab in either offline viewer. The simulation runs locally. No control on this page transmits RF.

![Simulated coded chirp in the desktop viewer](chirp.png)

## First experiment

Start with 80 MS/s, 20 MHz and 51.2 µs. At 80 MS/s you can also select the exploratory 40 MHz sweep. Switch between the up/down pair and phase-coded quartet. Compare the direct path with the 25% echo. **New trial** draws fresh noise. The phase history resets when the waveform or scenario changes. The quartets alternate up and down slopes with phase signs + + + − and combine coherently in a single matched filter. The time shown is the total duration across all ramps.

**Open IQ** reads one canonical little-endian C3 capture, up to 16,380 words. Choose the correct rate and reference first. The orange traces show the imported data and blue shows a synthetic comparison at the displayed settings. The clock of a bare file is unknown. A score below 0.35 produces a warning. This heuristic does not establish that the transmitter sent the selected signal. The beat spectrum uses the reference aligned to the nearest fitted sample. The matched response shows relative magnitude versus start position at the nearest frequency bin. Neither plot is a calibrated distance axis.

**Export reference** saves floating-point complex samples as JSON. **C5 words** packs the reference for the [ZSDR C5 replay API](https://github.com/cyber-murmel/zsdr/blob/85de6c4546d96e401ab9a95046195cf3f227a463/include/zsdr/zsdr_replay.h), with signed 10-bit I low and Q high in little-endian 32-bit words. The serializer limits the peak component to 511 counts. Rate and length appear in the filename. Only 40 and 80 MS/s apply. This binary is neither a C3 recording nor a tested C3 transmit format. No board is programmed.

## Timing and phase comparison

Each entry gives **differential timing RMSE in ns / wrapped phase RMSE in degrees** for two receivers. The new trials use 100 pairs per row per scene. All fits contribute. [10 MHz results](lab-10.json), [20 MHz results](lab-20.json) and [40 MHz results](lab-40.json) include relative carrier offset RMSE in Hz. Wi-Fi and pilot controls repeat unchanged between sweeps.

| MS/s | Reference | Direct | One echo |
|---:|---|---:|---:|
| 16 | Previous packet test | 4.32 / 1.29 | 5.96 / 4.30 |
| 40 | Previous packet test | 1.67 / 0.99 | 4.15 / 4.10 |
| 80 | Previous packet test | 0.93 / 0.96 | 3.91 / 4.11 |
| 16 | Wi-Fi L-LTF | 0.300 / 1.024 | 4.059 / 4.298 |
| 16 | Continuous pilot | — / 0.423 | — / 13.590 |
| 16 | Linear up · 10 MHz | 156.488 / 102.284 | 165.502 / 106.954 |
| 16 | Up / down · 10 MHz | 0.304 / 0.454 | 9.183 / 6.709 |
| 16 | Phase-coded quartet · 10 MHz | 0.307 / 0.410 | 9.099 / 6.723 |
| 40 | Wi-Fi L-LTF | 0.220 / 0.706 | 3.794 / 3.783 |
| 40 | Continuous pilot | — / 0.235 | — / 13.481 |
| 40 | Linear up · 10 MHz | 10.425 / 18.744 | 32.781 / 62.875 |
| 40 | Up / down · 10 MHz | 0.254 / 0.276 | 9.199 / 6.723 |
| 40 | Phase-coded quartet · 10 MHz | 0.270 / 0.265 | 9.072 / 6.710 |
| 40 | Linear up · 20 MHz | 10.856 / 39.026 | 27.067 / 87.163 |
| 40 | Up / down · 20 MHz | 0.233 / 0.467 | 2.804 / 3.122 |
| 40 | Phase-coded quartet · 20 MHz | 0.237 / 0.283 | 2.750 / 3.041 |
| 80 | Wi-Fi L-LTF | 0.124 / 0.496 | 3.784 / 3.806 |
| 80 | Continuous pilot | — / 0.169 | — / 13.506 |
| 80 | Linear up · 10 MHz | 10.765 / 19.372 | 28.678 / 55.029 |
| 80 | Up / down · 10 MHz | 0.250 / 0.260 | 9.217 / 6.712 |
| 80 | Phase-coded quartet · 10 MHz | 0.228 / 0.177 | 8.986 / 6.693 |
| 80 | Linear up · 20 MHz | 7.051 / 25.369 | 25.843 / 89.326 |
| 80 | Up / down · 20 MHz | 0.236 / 0.420 | 2.801 / 3.121 |
| 80 | Phase-coded quartet · 20 MHz | 0.233 / 0.221 | 2.773 / 3.073 |
| 80 | Linear up · 40 MHz | 6.342 / 45.818 | 27.936 / 104.921 |
| 80 | Up / down · 40 MHz | 0.230 / 0.773 | 0.750 / 1.559 |
| 80 | Phase-coded quartet · 40 MHz | 0.225 / 0.245 | 0.723 / 1.401 |

**80 MS/s follow-up.** With the same sample rate, widening the coded sweep from 20 to 40 MHz cut timing RMSE by 74% and phase RMSE by 54% in this echo distribution. Direct-path phase was slightly worse. The model assumes a flat 40 MHz path and includes no channel filter. Actual C3 bandwidth and arbitrary replay remain unverified. A 51.2 µs waveform occupies 4,096 of the 16,380 samples available at 80 MS/s. The whole buffer lasts 204.75 µs, so arrival-window misses matter in hardware.

**Interpretation.** Use Wi-Fi training for the stock C3 bench. If replay becomes available, test the 20 MHz quartet first. At 40 MS/s with one echo it improves timing by about 28% and phase by about 20% relative to the new L-LTF control. The 10 MHz chirps fare worse in multipath. Doubling the rate to 80 MS/s gives little additional benefit in this echo model. The gap between the pair and quartet is small. One rising ramp couples delay with oscillator error along a frequency–delay ambiguity ridge. Its apparent timing depends heavily on the grid search. A continuous pilot supplies phase at sample zero with no unique delay.

The [previous packet simulation](../../firmware/c3_iq_align/simulate_rotation_rates.py) included long trigger leads, full packets, payload gating, sample clock drift accumulated before arrival, fixed-bandwidth noise and shared accepted trials. This new experiment isolates waveform fitting on short buffers. Its numbers cannot establish a firmware improvement. The 8 µs Wi-Fi reference receives less energy than a 51.2 µs chirp at the same nominal power. The comparison also changes bandwidth and processing. The coded quartet changes both the number of slopes and the phase code, so these results cannot isolate the code's contribution.

The [benchmark](../../apps/rf/benchmark.cjs) uses a deterministic seed, random 1–3 µs arrivals, independent ±100 kHz carrier offsets and ±10 ppm clock skew, random receiver phase, 10-bit quantization and complex white noise at nominal 20 dB per sample. Noise is independent across samples, so faster sampling can improve fits artificially. The echo has 25% field amplitude, random phase and a 25–110 ns excess delay. There is no measured analog filter, drift across separate captures, packet loss or array calibration in this model. The simulation uses analytic delayed signals and the coarse estimator uses a 32-bit dual accumulator reference inspired by [Adiuvo](https://www.adiuvoengineering.com/post/microzed-chronicles-chirp-generation). At 16 MS/s, lengths round to whole samples per ramp. The global search scans fully captured lags and roughly ±125 kHz offset, followed by local refinement. The single ramp uses grid timing only. The 16 MS/s Wi-Fi model omits the outermost carrier pair.

## What displacement sensitivity means

For an isolated path in air, the magnitude of the phase change is 360° times the path change divided by the wavelength. At 2.44 GHz one degree corresponds to **0.341 mm of path change**. If the measured phase *difference* has 1° RMS noise, a three-standard-deviation threshold corresponds to about 1.02 mm one way or 0.51 mm for normal reflection. For two independent readings with 1° RMS each, the difference has √2° RMS. Use empty-scene repeats to measure that difference directly.

For a bistatic reflection the change depends on both path legs and the direction of motion. Some directions barely change the path. Oscillator resets, cable movement, multipath, phase wraps and tissue propagation complicate this conversion. Millimetre motion detection does not imply millimetre image resolution.

## C3 replay investigation

The earlier [A17 study](../hex64/A17-ringlab-iq-software-backlog.md) documented C5 loop replay. [Original ESP-SDR C5 source](https://github.com/ESPARGOS/esp-sdr/blob/e60568437df0fac3a38764fb91eb2ed6d8db80c6/main/c5_main.c) contains emit_dma. The current [ZSDR replay implementation](https://github.com/cyber-murmel/zsdr/blob/85de6c4546d96e401ab9a95046195cf3f227a463/lib/zsdr/src/zsdr_replay.c) targets C5 and S31. The S3 has a separate path. No matching C3 backend was found. The [C3 receiver](https://github.com/ESPARGOS/esp-sdr/blob/18edfec1d3ca0477a99aaf9c7a4158bb55ee7b0b/main/targets/esp32c3/receiver.c) reserves a 64 KiB capture bank. The rotation firmware sends ESP-NOW packets. The optional CW test only selects a tone.

A read-only inspection of ESP-IDF 25fe69f946311abdaf9ad56591f25fedbc20ac98 found a 290-byte dactrig function in components/esp_phy/lib/esp32c3/librftest.a (SHA-256 2502788b25b8e52d71fdb52ebad4f73ae91a2af949d7444d92010c07ca0dd6b0). It fills a ramp at the **same 0x3fcb0000 bank** as the receiver, masks the length to 14 bits, triggers the DAC test and polls for completion without a timeout. Calling it would overwrite an uploaded waveform. The symbol alone cannot establish sample packing, DAC rate, RF routing, phase continuity or safe power control. Avoid concurrent capture and playback.

The [C3 fixture implementation](../../firmware/c3_iq_align/IQTX.md) now supports a bounded upload, an optional GPIO trigger and a paired receiver capture. Single-board tests reported DAC completion at 40 and 80 MS/s. The first USB receiver check could not confirm radiation. Verify known positive and negative baseband tones, ordering, image rejection, duration, level and repeatability before chirps. Compare repeated empty-scene and known-motion measurements. The original waveform benchmark was entirely simulated.

## Reproduce from the repository root

```sh
node apps/rf/test_chirp.cjs
node apps/rf/benchmark.cjs 100 10 > docs/console/lab-10.json
node apps/rf/benchmark.cjs 100 20 > docs/console/lab-20.json
node apps/rf/benchmark.cjs 100 40 > docs/console/lab-40.json
.venv/bin/python apps/rf/build.py
```

## Chimera motion study

The [results](chirp-motion.json) are a baseband simulation with measured impairments. The earlier synthetic 80 MS/s benchmark measured waveform fitting in one short buffer. Here the task is to predict the change in receiver-pair phase between two bursts. The earlier 0.245° direct-path quartet RMSE at 40 MHz and the new 3.47° median at 10 MHz answer different questions.

### Data and controls

We checked the two local archives against SHA-256 digests on Chimera. Each run contains three fixed-role series of 16 attempts with two receivers. Every raw file passed CRC. The [pair checks](../../firmware/c3_iq_align/pair_phase.py) accepted 42 of 48 attempts in fixed0 and 39 of 48 in fixedRepeat. Results are conditional on Wi-Fi acceptance. They omit missed windows, acquisition failures and the unknown chirp RF response.

* Use the original first 160 µs of each receiver recording as two consecutive 80 µs complex backgrounds, after removing each segment's DC component. Both segments end before the first packet. This preserves recorded noise and interference. Scale signals to the estimated RMS level of the received first packet. The median estimated SNR was 13.8 dB.
* Use each receiver's fitted carrier offset, with median absolute value 6.87 kHz. Fit relative clock skew separately in each series by regressing the difference in local arrival times against scheduled elapsed seconds. The absolute slopes span 0.83–3.82 ppm. This is a relative timing estimate that includes trigger and fit errors. It cannot identify either ADC's absolute clock rate.
* Use measured packet spacing from 190 to 406 µs. In the default stress case, add the measured signed Wi-Fi prediction residual to the second receiver's second burst. This includes estimator noise as well as drift, so the model can count some noise twice. Select **No added error** for the sensitivity check with carrier offset, skew and real background only. For example, up/down median error falls from 3.36° to 1.61°. The recorded Wi-Fi comparator uses the original phase residual directly with synthetic path changes.
* The motion study assumes known nominal start, fixed gain and 80 µs at 16 MS/s. It does not validate analog bandwidth, transmit power, timing acquisition, clock continuity over 350 ms or imaging resolution. One short series per sender limits the precision of the percentages.

### Waveforms and estimator

All modeled chirps sweep ±5 MHz. The up/down waveform uses two 40 µs ramps. The quartet uses four 20 µs alternating ramps with signs + + + −. The repeated train has four up/down pairs of 10 µs ramps with continuous phase at the joins. Each 2 µs block is projected onto its complex reference. Fit unwrapped receiver-pair phase against time and instantaneous frequency to separate residual carrier offset from delay. Use the first burst's slope to predict the second burst's phase. Both paths use the same nominal time origin.

The bracket uses a 20 µs pilot at +1.25 MHz, a 40 µs up/down probe, then another 20 µs pilot. Subtract the average of both pilot phases from the central probe phase in each burst. This cancels linear drift when the bypass is stable. The shared-path control applies the same scene to the pilots, which also removes much of the target change. A low stationary error alone is insufficient evidence of motion sensitivity.

### Detection

Model two hypothetical reflector positions in air at 2.412 GHz. The receiver under test sees either an isolated moving reflection or a fixed direct field plus a moving echo with 3 ns excess delay and 10% or 25% field amplitude. The reference receiver stays fixed. Under normal reflection, displacement d adds 2d of path. Apply the corresponding phase shift across the sweep. Mixed cases average eight equally spaced initial echo phases on each recording. They are repeated scenarios on the same noise, not additional independent observations. A displacement step is a comparison of channel states, not a velocity estimate or measured trajectory.

For each method and scene set a gate from the absolute stationary phase changes in fixed0. Test fixedRepeat at 0, 0.1, 0.25, 0.5, 1, 2, 3, 5, 7.5 and 10 mm. The default uses three times training RMS. The alternative uses the empirical 95th percentile. A hit means absolute wrapped phase change exceeded the gate. The zero row gives observed false alarms. Report the first tested step reaching 90% hits and staying there for every larger step. A 95th percentile gate on a small training set does not guarantee 5% false alarms. For the independent bracket with an isolated target it gave 92.3% hits at 0.5 mm but also 17.9% stationary false alarms.

### Reproduce locally

The private folders must contain the original fixed0 and fixedRepeat runs with subdirectories 0, 1 and 2. The intermediate NPZ contains raw background IQ. Keep it outside version control. The bundled report works without the captures.

```sh
.venv/bin/python firmware/c3_iq_align/chirp_profiles.py build/three-usb build/three-usb/background.npz
.venv/bin/python firmware/c3_iq_align/chirp_motion.py build/three-usb/background.npz docs/console/chirp-motion.json
.venv/bin/python apps/rf/build.py
node apps/rf/test_chirp.cjs
```

The [USB-only hardware check](../../firmware/c3_iq_align/IQTX.md#usb-frame-experiment) used a different carrier, a real DAC request and two C3 receivers. It did not supply the simulated chirp measurements.
