# SAWAIZ ESP32-C3 IQ phase/clock bench firmware

For one sender and two receivers on stock boards use the [C3 rotation guide](ROTATION.md). For RX-only checks start with [three C3 receivers](TIMING.md#first-day-with-three-c3s). See the [direct IQ timing and trigger guide](TIMING.md) for the new C3 fixture, C5 receiver port, packet comparison and measured-data workflow.

For the stock-clock board test, [compare 16, 40 and 80 MS/s](ROTATION.md#sample-rate-comparison). Start with `--rate-msps 40`. The firmware selects the trigger timing and capture divider for that session. [Synthetic IQ results](rate_results.json) include timing, phase and packet-window coverage.

This is the **first raw-I/Q timing experiment** for the C3 boards. It adds an
optional diagnostic command to the open [ESP-SDR](https://github.com/ESPARGOS/esp-sdr)
ESP32-C3 receiver. The command captures a CW pilot, estimates its phase,
frequency and shared-reference clock error, and returns the untouched raw C3
words.

**Status:** the portable estimator, command parser and capture client pass
host tests, the two-device simulation runs, and the patch applies cleanly to ESP-SDR commit
`18edfec1d3ca0477a99aaf9c7a4158bb55ee7b0b`. **All four target images built on Chimera with ESP-IDF 6.2. Physical captures are outstanding.** See [A18](../../docs/hex64/A18-c3-iq-alignment-firmware.md)
for the model, evidence and unresolved timing-epoch question.

## Files

| File | Purpose |
|---|---|
| [main/common/sawaiz_iq_align.h](main/common/sawaiz_iq_align.h) | Portable result/API definitions and C3 raw-word convention |
| [main/common/sawaiz_iq_align.c](main/common/sawaiz_iq_align.c) | Block phase correlation, unwrap, slope fit and shared-reference clock estimate |
| [main/common/sawaiz_iqalign_command.h](main/common/sawaiz_iqalign_command.h) | Optional `IQALIGN` protocol command with argument/gain/clipping guards |
| [tools/align_cli.c](tools/align_cli.c) | Host sidecar used by the simulation and archived captures |
| [tests/test_sawaiz_iq_align.c](tests/test_sawaiz_iq_align.c) | Estimator unit tests at 80, 40 and 16 MS/s |
| [tests/test_command.c](tests/test_command.c) | Command parser, arming, gain guard, header and raw-payload tests |
| [capture_c3_iqalign.py](capture_c3_iqalign.py) | Serial capture tool for the C3 board |
| [simulate_c3_iq_align.py](simulate_c3_iq_align.py) | Two independent-node host simulation using the compiled estimator |
| [esp-sdr-c3-iqalign.patch](esp-sdr-c3-iqalign.patch) | Patch against the pinned ESP-SDR tree |
| [esp-sdr-base.txt](esp-sdr-base.txt) | Upstream repository, commit and licence record |

## Apply and build on C3

The firmware is an optional CMake option, off by default. Use a clean upstream
checkout at the recorded commit. Do not apply the C5 phase-kit here; it targets
different files and a different diagnostics path.

```sh
git clone https://github.com/ESPARGOS/esp-sdr.git ~/esp-sdr
cd ~/esp-sdr
git checkout 18edfec1d3ca0477a99aaf9c7a4158bb55ee7b0b
git submodule update --init --recursive -- components/esp-dsp
git apply --check /path/to/repo/firmware/c3_iq_align/esp-sdr-c3-iqalign.patch
git apply /path/to/repo/firmware/c3_iq_align/esp-sdr-c3-iqalign.patch
```

Install the ESP-IDF revision listed for `esp32c3` in the upstream
`firmware-targets.json`, source its environment, then build in a separate
directory:

```sh
idf.py -B build-c3-iq -DIDF_TARGET=esp32c3 \
  -DSDKCONFIG=build-c3-iq/sdkconfig \
  -DSDKCONFIG_DEFAULTS=sdkconfig.defaults.esp32c3 \
  -DSAWAIZ_C3_IQALIGN=ON build
```

The option is cached. Remove the build directory or reconfigure with
`-DSAWAIZ_C3_IQALIGN=OFF` to return to the unmodified command set. The extra
command is a bench diagnostic, not a release firmware feature.

## Host tests and simulation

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

The simulation builds the actual C estimator, runs it on synthetic C3 raw
words from two independently clocked nodes, and applies the resulting
corrections to a common wideband test waveform. It writes
[summary.json](../../results/c3_iq_align/summary.json) and the
[validation figure](../../renders/c3_iq_align_simulation.png).

## Bring-up gates and viewers

`pull_c3_bench.py --demo` writes a three-node session, plants a 37° TX→RX→TX
gap in `txrx_observer.raw`, and scores the session with
[validate_c3_session.py](validate_c3_session.py). A capture fails if it clips,
changes gain, misses the estimator, sits within about 1 dB of full scale,
or falls short of 12 dB SNR, 20 dB image rejection, or 2° phase RMS. The
reported clock ppm must match the shared-reference formula. Three-node
"triangle closure" is an algebraic identity and is not a gate. Repeat rounds
(`--repeat`) write `stability.json`; the clock standard deviation must stay
within 0.5 ppm.

The same run refreshes two offline viewers from `viewer.json`:

- [Desktop](../../apps/c3_desktop/index.html) — gates, spectrum, phase fit, constellation
- [Vision Pro](../../apps/c3_vision/index.html) — one large panel per board for a wide Safari window

Open either file locally. On Vision Pro, use Safari and stretch the window so the three boards sit side by side. `checks_c3_bench_view.py` rebuilds the demo and both viewers.

## Bench command protocol

Configure the C3 receiver first. Use **manual fixed gain**; hardware AGC is
rejected by `IQALIGN`. Choose a gain code from `LIMITS?` and tune with `FREQ`.
`CAPPHASE` is optional but repeatable:

```text
GAIN MANUAL 42
FREQ 2412
CAPPHASE FIXED 0
IQALIGN 16380 1 1250000 2413250000
```

The example tuning/gain code is illustrative. The C3 must physically receive
the pilot at 2.41325 GHz: 1.25 MHz above a 2412 MHz nominal LO. Check the
source frequency, splitter path and attenuation before using it. The C3 is
receive-only in this experiment; it does not transmit a pilot. Do not exceed
the receiver's RF input range.

`IQALIGN <samples> <rate> <pilot_offset_hz> <pilot_rf_hz>` accepts:

- 512–16380 samples and C3 rate codes `0` (80 MS/s), `1` (40 MS/s) or `6`
  (16 MS/s);
- a signed pilot offset of 0.1–5 MHz and below `0.45 * sample_rate`;
- the known positive absolute pilot frequency in Hz for the shared-reference
  clock estimate;
- fixed manual gain with gain verified applied.

On success it sends one header line followed by exactly `samples * 4` bytes of
raw little-endian C3 words:

```text
IQALIGN <n> <rate> <phase_rad> <freq_offset_hz> <phase_rms_rad> <freq_stderr_hz> <snr_db> <clock_ppm> <start_us> <capture_us> <crc32hex>
```

`start_us` is the C3's local software timer immediately before the trigger;
it is not an ADC sample time or a cross-device timestamp. `CAPS` appends
`IQALIGN`, and `IQALIGN?` returns the syntax.

The second 10-bit field of IQALIGN and unpacked CAP20 samples
is `-Q`. Decode standard complex I/Q as `I - jQ_wire`; the test tools and
command preserve that convention. `IQALIGN` returns the raw words, not an
8-bit or packed rewrite, so gain bits and later phase reprocessing survive.

## Serial capture on the host

Install the host dependency and pass the C3 port, absolute pilot frequency and
output prefix:

```sh
.venv/bin/python -m pip install pyserial
.venv/bin/python firmware/c3_iq_align/capture_c3_iqalign.py \
  /dev/cu.usbmodemXXXX 2413250000 --pilot-hz 1250000 \
  --center-mhz 2412 --n 16380 --rate-msps 40 \
  --manual-gain 42 --fixed-phase-us 0 --set-frequency \
  --output results/c3_iq_align/nodeA
```

Use `--baud 2000000` for the C3 UART0 path; native USB Serial/JTAG ignores the
baud argument. The tool saves `.raw`, `.iq.npy` and a metadata `.json`, and
checks the raw payload CRC32.

## What the estimate is and is not

For a common CW pilot at absolute frequency `f_p`, the phase slope in a C3
capture is the residual digital frequency `delta_f` in nominal sample time.
Under the **shared-reference model** where the C3 LO and ADC clock both scale
with the same 40 MHz crystal, the fractional clock error is

\[
\epsilon = -\frac{\Delta f}{f_p+\Delta f},
\]

and `IQALIGN` reports `1e6 * epsilon` in ppm. This assumption must be checked
on the board; a single tone cannot separately identify LO offset and ADC clock
skew if those clocks do not share a reference. A two-tone or chirped source is
the next discriminator.

The simulation aligns two streams only after giving both captures the **same
true start time**. The firmware measures each device's clock/phase but does
not by itself establish a common absolute epoch. The C3's local `start_us`
timestamps are in independent timer domains. For a real two-board run, use a
shared capture event or add a known wideband/chirped timing marker that
resolves the epoch; a single CW pilot leaves the absolute wrap ambiguity.
