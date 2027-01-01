# A18 · ESP32-C3 raw-I/Q phase and clock-alignment firmware

**Date:** 27 December 2026  
**Decision:** the first raw-I/Q timing bench targets the **ESP32-C3**, using the open ESP-SDR C3 receive path. The selected A16 C5 geometry/MCU and the unresolved C5 calibration provision do not change.

**Status:** the portable estimator, `IQALIGN` command parser, raw capture tool and two-node host simulation exist and pass host tests. The optional ESP-SDR patch applies cleanly to commit `18edfec1d3ca0477a99aaf9c7a4158bb55ee7b0b`; the relevant upstream C3 command, burst-command, capture-packing and `CAPPHASE` host tests pass with the option off by default. **Both ESP-IDF C3 builds passed on Chimera. The continuous-pilot experiment remains unverified.** The [three-board packet runs](../../README.md#three-c3s-on-chimera) tested ESP-NOW training fields with independent receiver clocks.

The implementation is in [firmware/c3_iq_align](../../firmware/c3_iq_align/README.md), with simulation results in [summary.json](../../results/c3_iq_align/summary.json) and the validation plot below.

![Host simulation of C3 IQ clock and phase alignment](../../renders/c3_iq_align_simulation.png)

## 1. Why C3 is the first IQ test

The C3 is the simplest open ESP-SDR receiver and already supports received raw I/Q at 80, 40 and 16 MS/s over native USB Serial/JTAG or UART0. It also has `CAPPHASE`, which places the start of a capture on the board's own 1 ms timer grid. It is therefore a better first bench target than adapting the experimental C5 phase-kit.

Relevant upstream properties:

| Property | C3 ESP-SDR behaviour | Consequence |
|---|---|---|
| Capture | Burst I/Q, at most **16,380** samples | 80 MS/s gives 204.75 µs, 40 MS/s 409.5 µs, 16 MS/s 1.02375 ms. There are gaps between captures |
| Gain | Manual or hardware AGC | The pilot test requires **fixed manual gain**; AGC gain changes are rejected |
| Raw word | I and Q in two signed 10-bit fields plus gain bits | The firmware command returns the raw words; no 8-bit or packed rewrite |
| Wire convention | The second transmitted field is `-Q` | Standard complex I/Q is `I - jQ_wire` |
| Start phase | `CAPPHASE FIXED <µs>` on the local microsecond timer | Repeatable within one device; it does **not** synchronize separate devices |
| Transmit | This open path is receive-only | A common external pilot/source is required for the first test |

The C3 raw-I/Q path is already upstream; this work adds a diagnostic measurement command and does not replace the selected acquisition architecture.

## 2. Measurement model

Two boards A and B receive the same continuous external pilot at absolute RF frequency \(f_p\). Nominal receiver LO frequencies may differ by tuning, but for this test each C3 is tuned to the same nominal receive frequency \(f_{LO,0}\). The pilot has nominal baseband offset

\[
f_{\mathrm{off}}=f_p-f_{LO,0}.
\]

Each C3 has its own crystal. Under the shared-reference model, the crystal error \(\epsilon_i\) scales both its LO and its ADC sample clock:

\[
f_{LO,i}=(1+\epsilon_i)f_{LO,0},\qquad
f_{s,i}=(1+\epsilon_i)f_{s,0}.
\]

With capture start \(t_{0,i}\), sample \(n\) is taken at

\[
t_{i,n}=t_{0,i}+\frac{n}{(1+\epsilon_i)f_{s,0}}.
\]

A pilot observed by device i rotates as

\[
z_i[n]\propto \exp\!\left[j2\pi\left(f_p-(1+\epsilon_i)f_{LO,0}\right)t_{i,n}\right].
\]

If the C3 LO were exactly nominal and its sample clock exact, the phase slope relative to \(f_{\mathrm{off}}\) would be zero. With the shared-reference error above, the residual digital frequency in nominal sample time is

\[
\Delta f_i=-\frac{\epsilon_i f_p}{1+\epsilon_i}
\quad\Longrightarrow\quad
\epsilon_i=-\frac{\Delta f_i}{f_p+\Delta f_i}.
\]

The firmware reports \(\Delta f_i\) in Hz and \(10^6\epsilon_i\) in ppm. This is a **shared-reference estimate**: if LO offset and ADC clock skew did not track the same crystal, one CW pilot could not separate them. That assumption needs a board-level two-tone or chirp check before it is used as a general timing calibration.

## 3. Firmware implementation

The optional CMake option `SAWAIZ_C3_IQALIGN` adds:

- `main/common/sawaiz_iq_align.c/.h`: portable block-phase estimator;
- `main/common/sawaiz_iqalign_command.h`: guarded `IQALIGN` command;
- a C3-only hook that records the local software trigger timestamp and adds
  `IQALIGN` to `CAPS`.

The hook is disabled by default. Nothing changes in the upstream command path
unless the build option is enabled.

### 3.1 Estimator

For each capture the estimator:

1. decodes the C3 10-bit words as standard \(I+jQ=I-jQ_{\mathrm{raw}}\);
2. rejects a gain change or an out-of-range/clipped capture;
3. removes the global complex mean;
4. splits the capture into short blocks (about 4 µs; 320, 160 or 64 samples at 80, 40 or 16 MS/s for a full capture);
5. correlates each block with the known nominal pilot exponential;
6. unwraps the block phases and performs a least-squares line fit;
7. reports the wrapped phase at sample zero, residual frequency, fit RMS, formal frequency standard error, pilot SNR, clock estimate and flags.

The fit is

\[
\phi(t)=\phi_0+2\pi\Delta f\,t,
\]

with 51, 102 or 255 full-length blocks at the three C3 rates for a 16,380-sample capture. Shorter captures retain at least 16 blocks where the API allows it. The estimator rejects adjacent-block phase steps above \(0.75\pi\), which is approximately the point where the chosen block spacing would alias a larger residual.

The estimator keeps only one 256-entry `double` phase array (about 2 KB) and recomputes the linear-fit time terms, rather than allocating separate phase, unwrapped-phase, time and magnitude arrays. The host clang compiler reports a 2,288-byte stack frame for the estimator function. That matters against the C3 main task's 8 KB configured stack; it is not a target worst-case stack high-water mark. The on-device implementation is deliberately post-capture: the radio performs one burst, then software computes the estimate. It is not a real-time per-sample PLL and does not alter the captured samples.

### 3.2 `IQALIGN` command

Syntax:

```text
IQALIGN <samples> <rate> <pilot_offset_hz> <pilot_rf_hz>
```

Guards:

- **512–16380 samples**;
- C3 rate codes `0` (80 MS/s), `1` (40 MS/s), `6` (16 MS/s);
- absolute pilot offset 0.1–5 MHz and below 0.45 of the sample rate;
- a positive known absolute pilot RF frequency;
- `GAIN MANUAL` with a successfully applied gain setting.

On success the reply is one header line followed by the untouched raw words:

```text
IQALIGN <n> <rate> <phase_rad> <freq_offset_hz> <phase_rms_rad> \
  <freq_stderr_hz> <snr_db> <clock_ppm> <start_us> <capture_us> <crc32hex>
```

`start_us` is the C3 timer value just before the trigger write. It is a local
software timestamp, not an ADC sample time or a common cross-device clock.
`IQALIGN` arms `CAPPHASE` for that capture when configured. Clipped samples are
rejected rather than silently returned as if the phase fit were trustworthy.

The companion [capture tool](../../firmware/c3_iq_align/capture_c3_iqalign.py)
checks the CRC, saves the raw 32-bit words and metadata, and decodes standard
I/Q for inspection.

### 3.3 Host correction derived from the measurement

For a successful per-node measurement \((\phi_{0,i},\Delta f_i)\), a host can
apply both phase and sample-clock correction:

1. Estimate \(\epsilon_i=-\Delta f_i/(f_p+\Delta f_i)\).
2. Resample the raw device stream from its stretched sample instants to the
   nominal grid, using interpolation at indices \(n(1+\epsilon_i)\).
3. Multiply by
   \(\exp[j2\pi\epsilon_i f_{LO,0} t_n-j\phi_{0,i}]\)
   to remove residual LO phase and set the pilot's phase at sample zero to
   zero.

The second step is what distinguishes clock/timing alignment from only
rotating phase. It depends on the shared-reference assumption above. It also
assumes a known nominal LO; verifying the alignment requires a wideband-enough
shared test waveform. It is not a claim of absolute delay resolution from one
tone.

## 4. Host simulation and result

The simulation compiles the same C estimator that the C3 firmware would run.
It generates C3 raw words for two independent nodes, invokes the compiled
estimator, and tests the correction. It is not a reimplementation of the
firmware math in Python.

Model parameters:

| Parameter | Value |
|---|---:|
| Samples per capture | 16,380 |
| Rates | 80, 40 and 16 MS/s |
| Nominal LO | 2412 MHz |
| Pilot | CW at 2413.25 MHz (1.25 MHz baseband offset) |
| Pilot amplitude | 115 counts |
| Common wideband test waveform | 31 complex tones, 4.4 MHz total span, 18 counts RMS |
| Noise | 2.2 counts RMS per I and Q component |
| Quantization | 10-bit signed components |
| Clock pairs | Four independent crystal-error pairs, 12 trials total |
| Capture start | Same true start for both nodes in the alignment check |

Results from [summary.json](../../results/c3_iq_align/summary.json):

| Simulation metric | Result |
|---|---:|
| Max absolute clock estimate error | **0.00162 ppm** (1.62 ppb) |
| RMS clock estimate error | **0.00066 ppm** |
| Max absolute pilot-phase estimate error | **0.00461 rad** (0.264°) |
| Minimum data-only correlation, raw/uncorrected | 0.00024 |
| Data-only correlation range, phase/LO correction without resampling | 0.96846–0.98463 |
| Data-only correlation range after full clock + phase alignment | **0.98493–0.98588** |
| Max residual pilot phase after alignment | 0.235° |
| Max relative clock error after correction | 0.00246 ppm |
| Clock-drift-equivalent relative timing error over one capture | **0.00050 ns** |

The full-correlation limit is dominated by the simulated additive noise and pilot removal, not by residual clock error. The phase-only baseline is worse at the lower rates, where the same ppm error produces a larger fraction of a sample over the longer capture. These numbers are host-model results at the stated SNR; they are **not hardware measurements**.

The raw no-correction correlation is low in this model because the two nodes also have independent LO phase, which is precisely what the pilot measurement removes. The phase-only and full-correction columns separate the contribution of timing resampling.

The 0.235° residual pilot phase corresponds to about **0.27 ps** at 2.41325 GHz. That is a simulated carrier-phase residual at one common-start pair, not an absolute trigger timing accuracy or an imaging-resolution result.

## 5. What is still missing

1. **Target build.** ESP-IDF and the pinned C3 toolchain are not installed in this workspace, so the actual C3 ELF was not built. The upstream patch applies cleanly and the new files pass host compilation/tests.
2. **Physical C3 captures.** No board has run `IQALIGN`. Gain linearity, clipping levels, LO/ADC common-reference behaviour, actual phase noise and the RF fixture have not been measured.
3. **Absolute epoch.** The simulation gives both captures the same true start time. A single CW pilot measures each device's clock/phase but does not establish which RF cycle or which capture epoch is common. The C3's `start_us` timer is local and unsynchronised. A real two-board test needs a shared trigger or a wideband/chirped timing marker, or the host must know the trigger offset.
4. **Separation of LO and sample clock.** The single-tone ppm estimate relies on both running from the same C3 crystal. A two-tone source or a chirp is required to measure them separately and to remove this assumption.
5. **Transmit.** The C3 path used here is receive-only. This does not implement C5/C3 coherent transmit, TX→RX→TX, or simultaneous RX/TX.
6. **Sustained streaming.** C3 has burst captures with gaps. The longer PSRAM record is not a gap-free 80 MS/s stream.

The immediate next bench sequence should be:

1. Build the patched C3 image with the upstream pinned ESP-IDF, then run the existing C3 host tests.
2. Drive two C3s from a common attenuated CW source with fixed manual gain and collect `IQALIGN` records. Check repeatability and agreement with a known frequency offset.
3. Repeat with two tones (or a chirp) to test the LO/ADC shared-reference assumption and separate sample-clock skew.
4. Add a shared capture event or timing marker and demonstrate waveform alignment from actually independent captures, not only a common-start simulation.
5. Only then move the calibrated raw-I/Q path to the C5 bench.

These tie to A17's [clock-tracking and phase-continuity backlog](A17-ringlab-iq-software-backlog.md): the C3 firmware implements the per-capture clock/phase measurement and host resampling component, while the TX/RX-turnaround and reference-interface work remains outstanding.

## 6. Reproduce and check

From the repository root:

```sh
cc -std=c11 -O2 -Wall -Wextra -Werror \
  -Ifirmware/c3_iq_align/main/common \
  firmware/c3_iq_align/main/common/sawaiz_iq_align.c \
  firmware/c3_iq_align/tests/test_sawaiz_iq_align.c -lm -o /tmp/test_iq_align
/tmp/test_iq_align

cc -std=c11 -O2 -Wall -Wextra -Werror \
  -Ifirmware/c3_iq_align/main/common \
  firmware/c3_iq_align/main/common/sawaiz_iq_align.c \
  firmware/c3_iq_align/tests/test_command.c -lm -o /tmp/test_iqalign_command
/tmp/test_iqalign_command

.venv/bin/python firmware/c3_iq_align/simulate_c3_iq_align.py
.venv/bin/python checks_c3_iq_align.py
```

The optional patch is against ESP-SDR commit `18edfec1d3ca0477a99aaf9c7a4158bb55ee7b0b`, recorded in [esp-sdr-base.txt](../../firmware/c3_iq_align/esp-sdr-base.txt). The patch and the new firmware files carry GPL-3.0-or-later identifiers to match the upstream licence. The serial capture tool needs `pyserial`; the simulator and PC-side estimator do not.
