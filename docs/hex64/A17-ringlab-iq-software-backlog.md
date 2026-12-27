# A17 · C5 native I/Q, phase continuity and the resolution/noise software backlog

**Date:** 27 December 2026  
**Source:** the [RingLab 27 December update](../references/ringlab-update-2026-12-27/RingLab-update.zip), archived byte-for-byte  
**Status:** planning and test design. The phase-kit has not been applied, compiled or run on SAWAIZ hardware.

> **Follow-up:** the first raw-I/Q firmware implementation now targets the **ESP32-C3**. [A18](A18-c3-iq-alignment-firmware.md) adds an optional ESP-SDR C3 pilot-measurement command, host tests and a two-node clock/phase simulation. It implements the per-capture clock-tracking piece below; phase-continuity experiments and absolute-epoch timing remain open.

> **Capability statement.** The ESP32-C5 receive chain produces digital I/Q, and upstream ESP-SDR work reports raw snapshots of it at up to **80 MS/s** through an **undocumented capture engine**. That is a demonstrated upstream receive capability, but it is not ordinary Wi-Fi CSI, not a stable public SDR API, and not an 80 MHz analogue bandwidth or sustained-throughput guarantee. The update also reports bounded C5 transmit waveform replay and a vendor-test CW path. None of that establishes phase continuity across a TX/RX turnaround or picosecond absolute timing.

## 1. What this changes

The useful "yes" is limited but important: **the C5 can expose digitally downconverted I/Q to test firmware**. SAWAIZ no longer has to assume that complex phase is available only as a channel coefficient from a fixed Wi-Fi receiver. Raw captures would let software see the waveform, estimate and remove clock and IQ errors, retain noise and clipping evidence, and choose correlation or time-domain processing after the fact.

The update does **not** turn ordinary Wi-Fi into an SDR, make RX and TX simultaneous, provide coherent multi-node transmit, or prove that a PLL keeps its phase across a mode switch. It also does not change the selected [A16](A16-ideal-c5-unit.md) geometry, C5HR8 + 16 MB flash configuration, two-SPDT hardware, CAD or the unresolved H/V/CAL conflict. The selected acquisition remains the [A15](A15-sequential-calibration.md) sequential baseline. Raw I/Q is an additional measurement and characterization path, not a replacement architecture.

| Claim | What the update reports | Status for SAWAIZ |
|---|---|---|
| C5 receive I/Q | ESPARGOS ESP-SDR demonstrates raw snapshots up to 80 MS/s using an undocumented capture engine | Reported upstream. This repository has no C5 capture; sample rate is not analogue bandwidth, sustained rate or a production interface |
| C5 arbitrary waveform transmit | ZSDR reports hardware replay of **16,383 words** at 40 or 80 MS/s, about **410 or 205 µs** of unique waveform; hardware repetition avoids CPU restart gaps | A bounded research path. Porting to ESP-IDF/ESP-SDR was estimated at 3–5 days for a prototype and 2–3 weeks for integration; it was not done. No matched native arbitrary-TX primitive in ESP-SDR was identified in the earlier review |
| C5 CW transmit | Vendor test-library calls such as `esp_phy_wifi_tx_tone`; ZSDR passes MHz while the generic IDF header describes channel numbers | Verify the exact linked RF test library, frequency convention, power and spectrum on a terminated shielded fixture |
| Phase across switching | ZSDR shutdown calls a TX-chain-off and retune; a receiver can resume without a retune; vendor initialization may still program the LO; no confirmed C5 lock flag | Unknown. RX→TX→RX is not proof of TX→RX→TX continuity |
| Phase-kit | RX→TX→RX, 1024-word captures, IDLE/FULL/HOLD. **Host tests passed; firmware compilation and physical tests are outstanding** | A proposed diagnostic, not a validated fix |
| Absolute timing | Raw phase can measure relative carrier phase very precisely under stable conditions | Software cycle counts and wrapper calls are not ADC trigger times. No picosecond-accuracy claim follows |

“Native” above means the receive baseband already forms I and Q. It does not mean the vendor exposes a supported raw-I/Q API, that all sampled bandwidth is flat and usable, or that transmit I/Q is coherently available.

## 2. Memory, capture and readout boundaries

These are the update's figures, not SAWAIZ measurements. Most were calculated for RingLab's **64-node** ring; A16 has **16 nodes**.

| Resource | Update value | Consequence |
|---|---|---|
| C5 SRAM | 384 KiB SRAM + 16 KiB low-power SRAM | Hardware capture uses reserved internal SRAM. Usable space depends on firmware and radio-bank allocation |
| Selected C5HR8 PSRAM | 8 MiB in-package | Useful for decimated bursts, reference logs and on-node processing. A16 has 16 × 8 MiB = 128 MiB nominal PSRAM, not 64 × 8 MiB |
| 7 MiB at 80 MS/s | **22.94 ms** as 32-bit words; **36.70 ms** packed as 10+10 bits | Storage equivalents only, and packing discards the gain bits. This does not show that the live capture path uses PSRAM or can stream continuously |
| Whole RingLab PSRAM | 64 × 8 MiB = 512 MiB; 64 × 7 MiB = 448 MiB | 512 MiB is the nominal count; 448 MiB is the example usable budget |
| Serial readout | 0.8 MB/s sequentially: **671 s** for 512 MiB, **587 s** for 448 MiB | A single slow serial path is a data-movement bottleneck, not a capture-rate result |
| Wi-Fi readout | 150 Mbit/s peak PHY in 40 MHz 802.11n; earlier UDP estimates 30–64 Mbit/s imply about **143–67 s** for 512 MiB on one shared channel | Planning estimates only. The same radio cannot simultaneously stream this traffic and perform a raw acquisition |

The 80 MHz Quad PSRAM interface cannot sustain 2.56 Gbit/s of continuous 80 MS/s × 32-bit data. The practical pattern is a short internal-SRAM hardware burst, followed by processing or decimation, then transfer to PSRAM if a longer software-visible record is needed. Any proposal for continuous raw capture needs measured DMA, memory-bandwidth and radio-performance evidence. The phase-kit's own capture is only 1024 words per interval.

## 3. The phase-kit and the test to run first

[phase-kit/README.md](../references/ringlab-update-2026-12-27/phase-kit/README.md) defines an experimental **RX→TX→RX** test at 2412 MHz. Its commands are:

| Command | Capture and switching sequence |
|---|---|
| `PHASE IDLE` | RX capture, 100 µs wait, RX capture; no transmit |
| `PHASE FULL` | RX capture, CW pulse, regular RX preparation, settle, RX capture |
| `PHASE HOLD` | RX capture, CW pulse, restore RX clocks/filter/gain without an explicit RX retune if calibration is not stale, settle, RX capture |

Every mode requires `frequency_mhz == 2412` and an unarmed burst state. The pulse is 100 µs with 100 µs settling and a requested backoff of 120 quarter-dB units. Captures are 1024 little-endian 32-bit words at nominal 80 MS/s. The header records software cycle counts, copy/turnaround counts and analog-wrapper calls before, during and after switching. The [bench script](../references/ringlab-update-2026-12-27/phase-kit/bench.py) fits a supplied pilot offset and saves raw arrays with the gain bits.

The [patch](../references/ringlab-update-2026-12-27/phase-kit/phase.patch) is against three base blobs listed in [base.txt](../references/ringlab-update-2026-12-27/phase-kit/base.txt). It has **not** been applied to this repository or to ESP-SDR here. Build it from a temporary ESP-SDR checkout, with its upstream ESP-IDF environment, and enable the cached `RINGLAB_C5_PHASE` option only for the experiment. The [host test](../references/ringlab-update-2026-12-27/phase-kit/test.c) mocks vendor calls and checks only command order, error handling and payload order.

Safety and interpretation gates from the update:

- **Do not transmit with an antenna attached.** Use a terminated, shielded fixture with attenuation and isolation, verify spectrum and power independently, and determine the linked library's MHz/channel convention before trusting a result.
- Start with RX only: `IDLE`, fixed gain, 240 MHz CPU, CAPPHASE disabled, the default 2412 MHz setting and an independent continuous pilot offset from centre. Close the upstream UI and feed the measured signed pilot frequency in the `I − jQ` convention.
- `PHASE HOLD` avoids one explicit retune but does not suppress every vendor PHY write. `FULL` deliberately takes the regular RX preparation path.
- The wrapper sees only calls routed through that symbol. Zero wrapper calls do **not** prove PLL continuity.
- Cycle timestamps mark software calls, not ADC triggers. The residual includes sampling jitter, pilot-frequency error, possible drift and any timing reference error. It is diagnostic, not an accuracy result.
- The 100 µs dwell excludes PHY call overhead. The 120 backoff is not an absolute power guarantee. TX phase must be checked separately against a coherent external receiver.
- There is no arbitrary TX, simultaneous RX/TX or established phase preservation in this kit.

### 3.1 Prefer TX→RX→TX with a continuous observer

The update's proposed follow-up is more direct than the implemented RX→TX→RX test. Let device A run **TX→RX→TX** while device B continuously observes A. A single-frequency carrier before and after the receive interval makes the observer's before/after phase the measurement. A CW carrier at the LO also avoids an arbitrary digital-waveform restart offset.

Device B does not need a clock physically synchronized to A. Two free-running crystals produce a phase that drifts continuously and can be fitted across the observed interval, provided B remains coherent throughout and its own timing is understood. What B must have is an independently verified raw-capture depth and continuity for the whole event. The update's illustrative 200 µs sequence is **not** evidence that B can capture that long: 16,000 complex samples fit inside the 16,383-word **TX replay** limit at 80 MS/s, but the observer's RX limit is a separate unknown.

Fit the observed phase before the gap, extrapolate to the resumed segment and take the wrapped residual:

\[
\phi(t)=2\pi\Delta f t+\phi_0+\text{drift terms}, \qquad
\Delta\phi=\operatorname{wrap}\left[\phi_{\text{measured}}(t_2)-\hat\phi(t_2)\right].
\]

Then use progressively more aggressive transitions:

| Test | Switching sequence | What it separates |
|---|---|---|
| A | Continuous TX | Measurement noise floor |
| B | Stop DAC playback → restart | Digital playback phase stability |
| C | Disable PA → enable PA | PA phase stability |
| D | TX → idle → TX | Transmitter power gating |
| E | TX → RX → TX without retuning | The desired operating mode |
| F | TX → full retune → TX | PLL reinitialization |
| G | TX → different frequency → original frequency | Frequency-hopping repeatability |

Evaluate where the hardware permits independent control. Repeat many times; the update suggests 10,000 and a circular histogram, but the number is a target, not a demonstrated sample budget. A circular mean plus spread is more informative than an ordinary mean for wrapped phase. Interpret the residual only after checking that IDLE itself has a stable distribution:

| Residual pattern | What it would mean |
|---|---|
| Clustered near 0° | Phase preserved within the measured spread |
| A stable nonzero offset, such as 37° ± 1° | A deterministic offset that software may calibrate |
| Only 0° and 180° | Possible divider ambiguity |
| Four discrete states near 90° spacing | Possible quadrature ambiguity |
| Uniformly random | Effective phase coherence lost in that transition |

Sweep the receive dwell over 10 µs to 100 ms. That separates an instantaneous switching error from accumulated oscillator drift. Captures longer than the hardware buffer require a continuous coherent reference or another method.

The following table is arithmetic, not an achieved result:

| Residual phase RMS | Equivalent time at 2.4 GHz | Equivalent time at 5.6 GHz |
|---:|---:|---:|
| 5° | 5.79 ps | 2.48 ps |
| 2° | 2.31 ps | 992 fs |
| 1° | 1.16 ps | 496 fs |
| 0.5° | 579 fs | 248 fs |
| 0.1° | 116 fs | 49.6 fs |

One picosecond is 0.2998 mm of one-way path or 0.1499 mm of normal reflector displacement. A 0.1 mm reference-plane displacement changes the normal path by 0.2 mm, or 0.667 ps. These are phase/timing residuals, **not imaging resolution**. The update explicitly calls the example timing and histogram values hypothetical. Until measured, none of these numbers is a target demonstrated by the kit.

## 4. The software-fix backlog

Priority means "do this first for useful evidence", not confidence that the fix works. **P0** prevents irreversible loss or decides whether coherent operation exists at all. **P1** uses raw measurements for calibration and noise reduction. **P2** tries to extract more resolution or usable information, with stronger model dependence and harder validation. Most items need firmware or TX control as well as host software; they are not all pure software-only changes.

### P0 · Capture, timing truth and the coherence go/no-go

**S01 · Preserve the raw word and full provenance.**

*Try:* Retain the complete 32-bit capture word, including the two signed 10-bit samples and any gain bits. Build calibrated, decimated and magnitude/phase views as derived products; never let them replace the raw data. Record node/board ID, hardware and firmware revision, scan/slot/burst ID, frequency, bandwidth, nominal sample rate, gain setting, switch/polarisation state, TX waveform, trigger/capture mode, pilot frequency and direction, temperature, timestamp source, clipping flags and dropped-frame indicators. Hash both raw and derived records.

*Why:* Raw I/Q makes later clock fits, noise studies and reprocessing possible only if the bits survive the first pass. An on-node FFT or an 8-bit conversion can hide precisely the information needed to diagnose phase, clipping and noise. The phase-kit's `.npy` output deliberately retains the original words and gain bits.

*Limit and gate:* Raw data consume the memory budget in §2. Prove bit-exact save/readback and reproducibility from raw through every derived result. Quantify the loss from any proposed 8-bit, 16-bit or compressed representation against raw before adopting it. Flag clipped or invalid frames; never average them silently.

**S02 · Measure and remove DC, IQ imbalance, gain error and compression.**

*Try:* Estimate DC and the 2×2 I/Q amplitude/phase correction from known CW pilots at one or more offsets, then apply the correction only to a derived copy. Check emitter/amplitude compression and receiver compression with known attenuator steps. Use fixed gain where possible, record the actual gain code and check whether AGC or switch changes occurred. Keep a per-frame noise estimate.

*Why:* A receiver's I and Q paths are not perfectly matched; image components and DC leakage bias weak-signal extraction. A raw IQ capture lets software estimate and compensate them rather than treating the receiver as ideal.

*Limit and gate:* A calibration can remove deterministic imbalance but cannot restore clipped or saturated samples. Verify image rejection, pilot residual and EVM before/after across gain, frequency and temperature; check that correction does not alter real target sidebands. This is not a substitute for front-end noise figure or dynamic range.

**S03 · Track clock frequency, drift and common phase over each capture.**

*Try:* Unwrap the pilot phase against sample time and fit frequency offset, initial phase and slow drift terms. Use a weighted linear/quadratic fit or a small Kalman/state-space model; report residuals. Correct a derived copy by complex rotation for phase and by fractional-delay resampling for sample-clock skew. Separate common-mode LO phase from path delay; measure both with the pilot and keep the distinction in the record. Keep complete frames and reference packets so the drift fit can be redone after the run.

*Why:* Two independent crystals always have an offset, and their phase difference scans continuously. Proper phase/clock tracking turns a drifting observable into a usable one and quantifies how long coherence lasts. Natural frequency differences can also support repeated equivalent-time experiments.

*Limit and gate:* A fitted offset is valid only over the interval and conditions where the model held. Do not fit through a lost reference, a retune or a suspected reset. Validate with a synthesized offset/skew, a splitter with a known delay, and held-out packets; compare residual phase, clock estimate and Allan-type drift. Random PLL resets and discarded phase cannot be recovered by a better fit. Event alignment, sample timing and carrier phase are three different quantities and must be logged separately.

**S04 · Establish timing truth before claiming precision.**

*Try:* Record hardware capture triggers and software timestamps separately. Use a known splitter delay, a common continuous pilot and an independent observer to measure actual capture start/stop and transition times. Cross-check with an oscilloscope or other external instrument where available. Calibrate and record fixed software/PHY call overhead rather than assuming the nominal command interval.

*Why:* The phase-kit can time a software call, but its own notes say those cycle counts are not the ADC trigger. A residual phase estimate at 1° or 0.1° is meaningless if the event alignment uncertainty is larger and unreported.

*Limit and gate:* Report uncertainty with every timing result; do not label a residual "picosecond accuracy". Software cannot back-date an unrecorded trigger. Freeze the radio configuration and verify that USB, logging, Wi-Fi and flash activity do not move the timing. The current 240 MHz CPU-cycle margin is an experimental setting, not proof of timing closure.

**S05 · Run the phase-continuity matrix and make it a go/no-go.**

*Try:* Execute the §3.1 TX→RX→TX tests with an independently observed continuous receiver. Start with A (continuous TX) and IDLE noise, then B–G where hardware permits. Repeat at multiple dwells and temperatures. Use circular statistics and check residual clusters against the known clock fit.

*Why:* This tells us which operation destroys coherence. The RX→TX→RX kit tests receiver recovery around a TX event; it cannot by itself measure transmitter phase continuity from the receiver's point of view.

*Limit and gate:* A reproducible offset can be calibrated; a uniform random distribution cannot. A zero wrapper-call count does not establish PLL continuity. Confirm the observer's actual RX depth independently of the 16,383-word replay limit. If transitions are random, the design must fall back to the sequential calibrated plan with an external reference and accept more frequent recalibration. Do not build a super-resolution claim on top of an unmeasured coherence assumption.

**S06 · Use PSRAM as a staged record, not as a continuous capture engine.**

*Try:* Double-buffer short hardware bursts in internal SRAM. For longer experiments, save raw bursts first, then decimate or time-align and place them in PSRAM. Use PSRAM for long decimated sweeps, reference packets, per-frame metadata and retrospective drift fits. Preload sweep plans and detach the RF-sensitive capture interval from bulk readout.

*Why:* Selected C5HR8 has 8 MiB PSRAM and the update's "longer memory helps sweeps and timing" is a valid motivation for storing references and history. It is not a reason to claim 80 MS/s × 32-bit continuous streaming through PSRAM.

*Limit and gate:* Measure achieved SRAM-to-PSRAM rate, dropped samples and RF noise with PSRAM active. A memory transfer during capture can add EMI or steal bus/CPU time. Keep a raw "audit" capture and a decimated production record until the decimation loss is quantified. The phase-kit currently uses 1024-word captures and a heap allocation outside the reserved modem bank; do not infer deeper continuous hardware capture from it.

### P1 · Use the full complex record to calibrate and denoise

**S07 · Average coherently, using measured weights rather than naive sums.**

*Try:* Group frames with the same frequency, gain, switch state, waveform and schedule. Estimate and remove each frame's phase/clock error, then form a complex weighted mean. Use measured noise covariance or an inverse-variance fit; optionally reweight by robust residuals. Keep the per-frame residual spread and a bootstrap or standard error.

*Why:* For independent, stationary, phase-aligned noise, coherent averaging reduces the noise contribution by roughly √N while preserving a stable coherent signal. This is a core minimum-noise software gain and can recover sensitivity otherwise lost to repetition.

*Limit and gate:* The √N gain is not automatic: clock drift, amplitude fluctuations, quantization, correlated interference and a changing target all limit it. Do not average across a mode, gain, channel, retune or reference epoch. Test on a repeated empty scene and a held-out target; compare noise reduction with phase residual and check for cancellation of the wanted signal.

**S08 · Subtract a phase-matched empty field, cancel common-mode pilots, and use lock-in where possible.**

*Try:* Measure empty and loaded scenes in the same schedule, calibration epoch, gain and switch states. Bring both to the same phase/amplitude reference before complex subtraction, preserving amplitude as well as phase. Use a continuous pilot's common-mode phase when receiver chains are fixed and the pilot path is calibrated. For weak target fields, compare a switched reference scatterer on/off and demodulate at the switch rate, while background coupling is held stable.

*Why:* Complex empty subtraction removes static direct coupling, ring/housing clutter and room response. A common pilot can reject shared LO phase noise. Lock-in detection can separate a weak target-induced field from an otherwise dominant direct path if the reference switches coherently and the scene is stationary.

*Limit and gate:* Common-mode cancellation works only to the degree the paths and gains are known; a pilot with drifting phase simply moves uncertainty elsewhere. A switching scatterer is an experimental reference, not yet hardware in A16. Target-dependent multiple scattering does not subtract with the empty field. Verify empty residuals over time and temperature, reciprocal consistency, switch transient suppression and gain/clip records. Do not cancel a real target by choosing a baseline that already contains it.

**S09 · Interpolate with reciprocal A–B–A brackets and interleave schedules.**

*Try:* Bracket a weak or uncertain measurement with reference captures, e.g. A–B–A, and estimate the phase/drift at B by interpolation only when the measured brackets support the model. Use reversed path orders and reciprocal links as independent checks. Interleave calibration and target slots so drift is observable across a scan. Report closure/triangle residuals and reject epochs where interpolation fails.

*Why:* This can cancel linear phase drift and turn repeated measurements into a self-consistency diagnostic. It also distinguishes a property of the path from a common-mode instrument offset when reciprocity and schedule order are controlled.

*Limit and gate:* A–B–A cannot interpolate a random PLL reset, a nonlinear jump or a lost reference. Brackets must be close enough for the measured drift curvature and their own noise must be included. Use a held-out reciprocal pair and compare with a simple non-interpolated estimate. Do not turn reciprocity into an assumption that hides a broken switch or a non-reciprocal calibration path.

**S10 · Use opposite-slope chirps and dechirping to separate clock error from delay.**

*Try:* For a repeatable linear chirp of slope ±k, dechirp against the receiver reference and estimate the beat frequency. The two directions give approximately

\[
f_{+}=\Delta f+k\tau,\qquad f_{-}=\Delta f-k\tau,
\]

so sum and difference separate a source/receiver frequency offset \(\Delta f\) from an apparent path delay \(\tau\). The update suggests two 100 µs sweeps spanning 20 MHz, which are 8,000 samples in total at 40 MS/s. Verify the convention against the actual waveform and hardware.

*Why:* A single beat frequency confounds oscillator offset with propagation/trigger delay. Opposite slopes provide a software discriminator once arbitrary or test-library chirps are usable.

*Limit and gate:* Requires a stable, repeatable chirp, calibrated delay, linear sweep and adequate SNR. Clock skew during the sweep, multipath and phase noise bias the fit. Validate against a known coax delay and a measured clock offset; compare with independent TX→RX→TX and splitter results. This is a timing/clock-calibration idea, not a bandwidth or image-resolution increase.

**S11 · Calibrate every path/state and de-embed the reference planes.**

*Try:* Measure complex gain, delay and phase for each transmitter, receiver, band, feed/polarisation state, frequency and switch state. Use known through/attenuator paths for transmission, open/short/load or appropriate standards for reflection, and the actual antenna/feed launches where CAL bypasses them. Record cable, connector, fixture and board reference planes. Treat each gain, retune or temperature epoch separately; store a calibration ID with every observation.

*Why:* The selected hardware has two feeds per band, switches with no CAL throw and many possible reference-plane errors. Raw IQ lets software separate and correct these terms instead of relying on a single aggregate phase.

*Limit and gate:* A calibration corrects only characterized paths; it cannot infer the scene contribution to a path that includes the scene, and switches/antennas can be non-reciprocal or state dependent. Validate with a held-out standard, known load and reciprocal closure. Pattern, housing, coil and mutual-coupling loading must be included before de-embedding is called physical. The unresolved separate calibration injection path in A16 remains a hardware gate.

**S12 · Add closure, robust phase unwrapping and self-calibration with held-out validation.**

*Try:* Use reciprocal pairs, triangle loops and a known reference to test consistency before reconstruction. Fit per-node complex gains, delays, clock terms and possible position errors jointly with the target model where the problem is overdetermined. Robustly reject outliers and unwrap phase using temporal/multi-frequency continuity; check 180° half-cycle and 90° quadrature ambiguities with a second known pilot/state instead of choosing a branch arbitrarily. Compare Huber/Tukey weighting, RANSAC-style rejection and covariance whitening against plain least squares. Prefer lower-dimensional calibration terms unless data support them.

*Why:* Real measurements contain corrupted frames, multipath and model error. Closure and reciprocity can catch some errors, and robust estimators can refuse outliers instead of spreading them into an image. Joint calibration can correct residual systematic errors that a one-path standard misses.

*Limit and gate:* Self-calibration can absorb the target or a real defect if unspecified. Check parameter identifiability with synthetic data, use a held-out standard and report residual maps. Never use the same forward model for synthetic truth and validation. Closure/reciprocity is a diagnostic under assumed linearity and matching reference planes, not proof of absolute accuracy.

### P2 · Extracting resolution and usable information

**S13 · Use all calibrated raw diversity, not just a magnitude image.**

*Try:* Combine the full complex data across frequency channels, H/V paths, reciprocal links, repeats and any available height/rotation positions. For a calibrated two-port/two-band channel, synthesize arbitrary transmit/receive polarisation only after measuring the full complex 2×2 transfer matrix. Compare a fixed total-time/energy budget so extra channels are charged for their acquisition cost.

*Why:* Frequency, polarisation, spatial and temporal diversity can improve conditioning, distinguish targets and reduce false peaks. Complex phase is the useful observable; discarding it loses information.

*Limit and gate:* More measurements are not automatically independent modes. A 2×2 polarisation matrix has at most two input and two output degrees of freedom; a switch or a higher gain code does not create a new physical channel. The selected A16 uses bands time-division-multiplexed, and raw I/Q does not make simultaneous H/V or dual-band capture true. Validate each increment against a matched baseline and report effective rank/Fisher information, not just pixel count.

**S14 · Reconstruct with a noise-aware, calibrated forward model rather than naive focusing.**

*Try:* Use the measured covariance to whiten the data, then apply matched/Born or nonlinear forward models with appropriate regularisation. Try multi-frequency joint inversion, sparse/edge-preserving priors and calibrated self-consistency, choosing regularisation by held-out data. Report resolution kernels, Fisher bounds and point-spread functions, not only a visually sharper image.

*Why:* Model-based inversion can suppress sidelobes and noise and can exploit known support or multiple scattering better than a magnitude backprojection. This is the most plausible software route to improved useful resolution after calibration.

*Limit and gate:* Software cannot recover spatial-frequency support, bandwidth, aperture or SNR that the hardware never measured. Super-resolution requires restrictive priors and is ill-posed; extrapolated detail must be treated as model output with uncertainty. Validate on held-out beads/phantoms, varied contrast and phase error. A sharper synthetic image from the same forward model is not proof. The current selected-ring scalar PSF is **33.1 mm at 2.4 GHz / 13.9 mm at 5.8 GHz**; raw I/Q may improve calibration and noise, but no better imaging resolution has been demonstrated.

**S15 · Use static indexed positions only where the geometry supports them.**

*Try:* Repeat a stationary scene at known mechanical index positions and register the fields before combining. The update's "three positions at 1.875° give 192 virtual positions" is for **RingLab's 64-node ring**: 64 × 3 = 192, and 1.875° is one-third of its 5.625° node step. For A16's 16 nodes, three positions would give **48 virtual positions**, but one-third of its 22.5° step is **7.5°**, not 1.875°; copying 1.875° would not produce an equivalent uniform fill.

*Why:* With stable, repeatable fields and accurately known positions, extra angular samples can fill sampling gaps and support model-based synthetic-aperture reconstruction. This is a proposal in the update, not a demonstrated result.

*Limit and gate:* The field and target must repeat between positions, the mechanics must reproduce position/orientation and cabling must not add a different phase each time. Interpolation is not new independent data. Rotating a ring relative to a fixed target changes aspect/sampling; it is not the rigid sub-pixel translation that [A8](A8-timing-motion.md) showed does not create new spatial-frequency support. Prove repeatability and compare at equal total measurement time. One ring still has no vertical resolution from indexing alone.

**S16 · Allocate measurements by measured information, not by a fixed sweep.**

*Try:* Under a fixed time/energy budget, adapt the number of repeats, frequency selection and dwell time using measured noise, clipping, covariance and Fisher information. Put more averaging where it improves conditioning or phase stability, and skip wasting slots on corrupt/clipped states. Preload candidate plans so adaptation does not add RF-mode transitions. Keep the selection rule and all rejected measurements in the record.

*Why:* A fixed 81-tone or equal-dwell schedule may spend time where the receiver is noisy or the model is insensitive. Adaptive allocation can improve effective SNR and parameter precision without claiming new bandwidth.

*Limit and gate:* Adaptation must not preferentially discard target-induced outliers or leak target information into the sampling policy. Hold out data, compare against a fixed schedule with equal total time and report bias/variance. Tuning/retune time is part of the budget. This is a lower-priority idea until S02–S07 supply reliable noise and phase estimates.

**S17 · Improve deterministic TX waveform fidelity, while accepting what phase resets cannot be fixed.**

*Try:* Where a coherent TX is available, use a CW carrier at the LO where possible to avoid a digital-playback restart offset. For replay, use hardware repetition for repeated blocks, choose waveforms that tolerate the 16,383-word limit, and calibrate deterministic IQ/filter/DC errors against an external coherent receiver before applying pre-distortion. Use known chirps, PN-like codes or training fields so the observer can do matched processing and fit both delay and phase. Check spectral occupancy and power independently.

*Why:* A known waveform lets software estimate its own channel and reject some deterministic transmitter errors. CW/replay choices can separate digital restart effects from PLL/PA effects in the §3.1 matrix.

*Limit and gate:* The vendor test path is not a general coherent transmitter. The 16,383-word limit bounds unique waveform duration; hardware repetition is not a new-waveform generator. Predistortion can correct only a repeatable error measured in a valid linear regime. A random PLL phase reset, an unknown LO reprogram or an unobserved PA state cannot be removed by software. Verify with a continuous external receiver and the same safety constraints as the phase-kit. This is research, not an A16 transmit release.

**S18 · Exploit known Wi-Fi training fields and natural clock offsets where they are valid.**

*Try:* Before arbitrary replay is integrated, use the known training fields and pilot structure of standard Wi-Fi packets as excitation/reference for channel estimation and CFO tracking. Separately test whether a free-running crystal's natural offset can sweep relative phase in a controlled repeat experiment, allowing equivalent-time characterization of a stable or repetitive waveform. Use the measured offset, not an assumed one.

*Why:* This can produce useful phase/clock information with available packets and can oversample a repeatable response without new hardware. The update explicitly distinguishes repeatable signals from discarded thermal/PLL phase.

*Limit and gate:* Wi-Fi packets exercise a fixed PHY and a finite set of waveforms; they are not arbitrary TX. Equivalent-time reconstruction depends on repeatability and on knowing the clock model, and cannot recover a one-time random event. Verify packet pilots do not reset or bias the transmitter in a way that invalidates the comparison. Raw I/Q should be the reference measurement where possible.

### Reliability and control ideas from the same update

These preserve data quality and updateability; they are not resolution or noise-figure improvements. They also require the radio to leave raw acquisition and listen on the correct channel.

**R01 · Make over-the-air updates recoverable.** Use signed broadcast updates with numbered fragments, redundant transmission or USB feedback, an inactive partition, image verification and rollback. Keep the node's RF/listening mode and update states explicit. Test on two boards before a ring. Do not update during an acquisition or let update traffic contaminate a measurement; record firmware revisions with every dataset.

**R02 · Make control and readout predictable.** ESP-NOW-style broadcast with logical node/layer IDs can carry schedules and preloaded sweep plans, while scheduled replies and USB bulk readout carry results. Authenticate commands and reject stale or wrong-node plans. A shared wireless channel is not the sensor data plane: it is half-duplex and competes with acquisition. Retain a reliable wired readback path. Verify actual throughput, slot timing, retries and recovery before scaling.

## 5. What "maximum resolution and lowest noise" can mean here

The software path should be judged by four separate results:

1. **Data integrity:** all raw words preserved; no silent clipping, drops, stale calibration or mode mixing.
2. **Phase/clock metrology:** residual and drift measured against known conditions, with trigger uncertainty stated separately.
3. **Noise:** coherent gain and variance checked against the measured noise covariance and drift, not asserted from the number of averages.
4. **Imaging:** held-out point-spread width, two-target separation, sidelobes, false peaks and robustness under the measured phase calibration errors.

No amount of software can recover bits that were clipped or discarded, frequency components the antenna/front end never passed, unmeasured independent spatial modes, or phase lost in an untracked random reset. Raw I/Q access improves what can be estimated and corrected; it does not alter the selected geometry, the antenna's usable bandwidth, the analogue noise figure or the time spent acquiring. The current A16 2.4 GHz ring has about a 50 MHz matched band in the single-ring model, and 80 MHz needs the optional second ring. The final RX trace width also depends on the measured preamplifier noise. Those are hardware limits that the backlog must characterize, not hide.

In particular, a 1° residual at 2.4 GHz is 1.16 ps of carrier phase. It is not a 1.16 ps range resolution, and it does not create a smaller PSF. Conversely, an impressive reconstructed picture does not prove phase coherence; the closure, repeatability and held-out tests above are the evidence.

## 6. Archive and provenance

The user-supplied file is preserved as [RingLab-update.zip](../references/ringlab-update-2026-12-27/RingLab-update.zip), SHA-256:

`963386b84eff09f0efc352bdc3dd0cfb5a67dee7c32a6686eca4c951d859ed65`

Its contents are extracted unchanged beside it:

- [conversation.md](../references/ringlab-update-2026-12-27/conversation.md), 209 lines.
- [phase-kit/README.md](../references/ringlab-update-2026-12-27/phase-kit/README.md), [base.txt](../references/ringlab-update-2026-12-27/phase-kit/base.txt), [bench.py](../references/ringlab-update-2026-12-27/phase-kit/bench.py), [test.c](../references/ringlab-update-2026-12-27/phase-kit/test.c) and [phase.patch](../references/ringlab-update-2026-12-27/phase-kit/phase.patch).

[checks_ringlab_update.py](../../checks_ringlab_update.py) checks the zip digest, the seven archive members and their extracted copies byte-for-byte. The archive is a record of the RingLab communication, not a SAWAIZ source release. The phase-kit was not applied to any board firmware or to this repository.

The update's other hardware discussions remain source notes rather than selected A16 decisions: it proposes a C5 48 MHz crystal (TST TZ3639A, 8.8 pF load, 22 Ω ESR, initial 12 pF C0G load capacitors assuming 2.8 pF parasitic), notes USB/boot-strap pin checks, an AP2112K thermal margin, SOP-8 flash sizing and SKY13418 logic-level incompatibility. None is a schematic sign-off or a replacement for the current A16 component/CAD gates. Phase noise is separate from crystal ppm tolerance, just as raw-IQ availability is separate from coherence.

Source pointers from the update: [ESPARGOS ESP-SDR](https://github.com/ESPARGOS/esp-sdr), [ZSDR](https://github.com/cyber-murmel/zsdr), [ZSDR transmit notes](https://github.com/cyber-murmel/zsdr/blob/main/doc/samples/transmit.md) and [ESP-IDF](https://github.com/espressif/esp-idf).
