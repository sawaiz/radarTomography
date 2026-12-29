# Timing from direct IQ

For rotating transmission on chip-antenna boards use the [single-image rotation test](ROTATION.md). The following RX-only and fixture instructions use different images.

For a later cabled fixture, use **two receivers and one shared broadband source** for the first timing experiment. Split the same event into a reference channel and a test channel. Change one known delay in the test path. Keep the CW test separate for carrier-phase stability.

The bench build is experimental. The GPIO markers are polled software timestamps in local microseconds. The delay estimator works on ADC samples. Neither the GPIO markers nor the USB arrivals establish a shared time epoch. No board measurements have qualified this code.

## First day with three C3s

**Install c3-rx on A, B and C.** Use three USB data cables, a powered hub if needed, and a board label for each port. Leave GPIO4 unwired for this test. A dev board with a permanently attached antenna can run the receiver checks. Do not run the fixture transmitter on that board.

1. Follow the [checkout and patch instructions](README.md#apply-and-build-on-c3) and activate the pinned ESP-IDF environment. Run the commands below in the patched ESP-SDR checkout. Use the actual port of one board at a time. Flashing overwrites its application, so back up any firmware that you need to keep.
2. For a local receiver-only build and flash, repeat the last command with each board's port.

```sh
idf.py -B build-c3-rx -DIDF_TARGET=esp32c3 -DSDKCONFIG="$PWD/sdkconfig-c3-rx" \
  -DSDKCONFIG_DEFAULTS=sdkconfig.defaults.esp32c3 \
  -DSAWAIZ_C3_IQALIGN=ON -DSAWAIZ_FIXTURE_TX=OFF build
idf.py -B build-c3-rx -p PORT_A flash
```

3. From RingLab's repository root, with the project environment active and serial monitors closed, run the following. Replace PORT_A through PORT_C with the discovered device paths.

```sh
python firmware/c3_iq_align/pull_c3_bench.py --list-ports
python firmware/c3_iq_align/three_c3.py --ports PORT_A PORT_B PORT_C \
  --gain 42 --output build/bench/first.json
python firmware/c3_iq_align/three_c3.py --ports PORT_A PORT_B PORT_C \
  --gain 42 --check-map build/bench/first.json --output build/bench/reconnect.json
```

The check uses pyserial and NumPy. It queries `BENCH?` for each board's eFuse MAC and role, rejects duplicate devices and checks the manual gain range and readback. The gain code is an example. Keep the JSON local because it contains device identifiers. Each new run needs a fresh output filename. Reorder the ports if the saved identity map changes.

Expect one PASS per board. At 16, 40 and 80 MS/s the tool checks 16,380 raw words, CRC, changing I and Q, no clipping and stable gain bits. These are requested sample rates. Timing accuracy needs an independent source. Lower gain if clipped. A timeout or ERR command warrants checking the flashed role, data cable, port and patch revision. After a clean pass, compare A/B/C with the same pilot. Then use broadband timing below.

### Single chip antenna test

These three USB-C boards each have one fixed RF path. Use RX on all three. No switch GPIO, H/V selection, antenna connector or shared clock is assumed. On 29 December Chimera built all three firmware roles with ESP-IDF 6.2. The fixture-only build drops the unused spectrum display buffers to stay below the protected IQ region. RX retains spectrum support.

After the USB checks, use a stationary Wi-Fi access point on a fixed 2.4 GHz channel with repeatable traffic. Place A as an unobstructed reference, B across the test object from the AP and C beside the AP looking toward the object. Leave enough separation to avoid clipping. Photograph the setup and record board orientation, positions, channel, gain, cable routing and hub. Keep hands away during captures.

1. Record repeated empty, object and empty-again blocks. Use the same gain and capture settings throughout. Verify that each block contains traffic and reject clipped or empty records.
2. Compare median burst power per board against its own empty baseline. Check reference drift and empty-to-empty spread before attributing a change to the object. C measures direct leakage plus multipath. Treat its response as a change in the combined field.
3. Swap B and C, repeat their empty calibrations and check whether the effect follows position. A separate 90° rotation test needs a fresh baseline. Board rotation also moves the ground plane and USB cable.
4. USB-only captures are asynchronous. Do not subtract complex fields between boards or claim phase-stepped interference. A timing experiment needs the same identifiable event in overlapping captures and clock/phase correction. Three fixed receivers alone cannot reproduce the simulated ring volume.

### Private bench build outputs

[build_bench.sh](build_bench.sh) runs inside the patched ESP-SDR checkout with ESP-IDF exported. It writes a new directory with a status file, logs, SHA256SUMS and one merged image per successful role. It never flashes a board. Check status.txt and run `shasum -a 256 -c SHA256SUMS` in the output directory. Use c3-rx.bin for the receive-only test and c3-rotate.bin for rotation. The merged C3 image includes the bootloader and partition table at the offsets chosen by IDF.

On Chimera, WSL setup logs are in `~/ringbench1229/{idf,finish}.log`. The Windows output root is `C:/Users/sawaiz/radarTomography/bench1229/firmware`. After setup, latest.txt points to the run directory. A missing file means no build has started or setup failed. Check individual build logs before accepting a role. Keep experimental images off the public release path.

## Receiver workflow

Apply [the patch](esp-sdr-c3-iqalign.patch) to the [pinned ESP-SDR revision](esp-sdr-base.txt). Use ESP-IDF revision `25fe69f946311abdaf9ad56591f25fedbc20ac98`. Build roles in separate directories inside that checkout.

```sh
idf.py -B build-c3-rx -D SDKCONFIG="$PWD/sdkconfig-c3-rx" -D IDF_TARGET=esp32c3 -D SAWAIZ_C3_IQALIGN=ON build
idf.py -B build-c5-rx -D SDKCONFIG="$PWD/sdkconfig-c5-rx" -D IDF_TARGET=esp32c5 -D SAWAIZ_C3_IQALIGN=ON build
```

The C5 port enables IQALIGN with its upstream 80/40/20/10/8/4 MS/s divider table. Use 40 MS/s initially. Check packing, gain readback and sample rates on hardware. C5 lacks the C3 verified gain flag. The timestamp precedes the vendor capture call. ARMCAP and TXRX are C3-only.

For two C3 observers connect a common rising edge to GPIO4 and share ground. Check pin availability on the specific boards. Keep the line low through arming and allow a long enough high level for polling. Place each RF event fully inside each recording with quiet margins. The first port is the reference. Substitute actual ports and a verified manual gain.

```sh
cd firmware/c3_iq_align
python pull_c3_bench.py --mode trigger --ports PORT_REF PORT_TEST --manual-gain 42 \
  --rate-msps 40 --center-mhz 2412 --cfo-limit 50000 --output-dir run1
```

Apply an external trigger after all receivers report ARMED. Each times out 4.5 seconds after its own arm. The trigger starts sampling. For a single event, inspect relative_timing.json. Retain the same captures for offline analysis. Each raw file uses canonical little-endian 32-bit words. CAP20 and CAP16 carry no gain bits so they cannot pass the gain verification gate. All formats require a matching DATA header, count, payload length and CRC. The ARMCAP metadata records trigger detection and software capture start.

## Three-event calibration

With independent receiver clocks use three isolated, broadband events in each capture. Send two over the same fixed reference path, one before and one after the test event. Both receivers must see all three. This requires a suitable source and a switched reference path or equivalent fixture. The CW command cannot synthesize these events.

```sh
python path_timing.py iq run1/nodeA.iq.npy run1/nodeB.iq.npy --fs 40000000 \
  --cfo-limit 50000 --bracket 0 5500 11000 4096
```

The same --bracket argument also works during capture with --mode trigger. The example selects three windows by start sample and common length. Adjust the indices to the recording. Leave the first sixteenth of each window quiet for DC estimation. Measure the empty fixture first, then pass its excess_delay_ps as --baseline-ps for the loaded capture. Skip --bracket for one isolated event. For a single event the lag includes both capture-start offset and relative propagation delay. Repeated triggers can shift by multiple samples.

The estimator searches carrier frequency offset, computes linear complex cross-correlation, refines fractional lag in the Fourier domain and rejects weak, ambiguous or narrowband records. It fits the change in lag between the reference events and interpolates the reference lag at the middle event. This cancels a constant relative start offset and first-order sample clock drift for a stable reference path. Keep the raw waveform, peak ratio, phase and CFO. A moving echo can dominate an apparently clean peak. Never interpret a CW phase-equivalent delay as absolute flight time.

## Complementary measurements

- For the [TUM Timestamps Unchained demo](https://github.com/tum-itsec/timestamps-unchained), use their separate generic-eval firmware and host-side/generic_data_capture.py. Run `python path_timing.py packets events.csv` on one acquisition. This reads the native who,what,id,ts/value CSV, pairs even/odd frame IDs, skips missing receptions and computes double-sided two-way propagation time and relative clock rate. Inspect individual exchanges, spread, and the lower-tail statistic. This is offline processing of packet timestamps. The TUM hooks and CSI are not integrated into the SDR image.
- For a coherent frequency sweep, run `python path_timing.py sweep sweep.csv` on ascending rows with header `Hz,empty_I,empty_Q,loaded_I,loaded_Q`. Reference each tone against a common monitor before combining retunes. The fit unwraps the phase of the loaded/empty ratio. Inspect the phase residual and the per-interval ambiguity bound. Frequency-dependent multipath can bias the slope.
- Retain the A20 reference interface. [ESPARGOS calibration](https://espargos.net/docs/calibration.html) motivates measuring each channel against a reference after tuning. This implementation does not assume phase continuity across retunes.

## Guarded TX/RX/TX fixture

Only use the optional transmitter in an attenuated, terminated, shielded fixture. No antenna. Check isolation and receiver limits first. Use the C3 receiver build for all observers. The dedicated source configures the [ESP-IDF RF test API](https://docs.espressif.com/projects/esp-idf/en/stable/esp32c3/api-guides/RF_calibration.html) and drives GPIO4. Never connect two outputs. With the setup verified, the source build is

```sh
idf.py -B build-tx -D SDKCONFIG="$PWD/sdkconfig-tx" -D IDF_TARGET=esp32c3 \
  -D SAWAIZ_C3_IQALIGN=ON -D SAWAIZ_FIXTURE_TX=ON build
```

For host mode txrx, use explicit --ports in TX, observer, optional reference order, --fixture-confirmed, --manual-gain, --rate-msps 16, --center-mhz 2411 and --tx-mhz 2412. The 1 MHz IF avoids DC. The host waits for each arm acknowledgment. The source completes the normal 3 ms setup before the trigger. It pulses the trigger, requests a 120 µs tone, switches to RX, records 16 samples per requested dwell microsecond, then requests another tone. The same-channel RX return uses an experimental 100 µs settling interval. Inspect the saved tx_dwell.raw and dwell.json for settling, clipping and flat samples. Switching and setup add time. Confirm both pulses, dwell IQ and all observer reports. The firmware verifies completion of a capture, while RF reception and power still need physical verification. Discard records missing an edge or pulse. A nominal 16,380-sample window lasts 1.024 ms at 16 MS/s. A slow transition may exceed that window.

## Reproduce the tests

From repository root run the following with the project Python environment.

```sh
python checks_ring_timing.py
python checks_c3_iq_align.py
python checks_c3_txrx_timing.py
python firmware/c3_iq_align/tests/test_capture_transport.py
python firmware/c3_iq_align/test_iq_precision.py
python em/torso32/timing_screen.py
```

The [precision screen](../../results/tomography/solver_check/direct_iq.json) uses a 500 ps change, 10-bit quantization, 18 MHz occupied bandwidth at 40 MS/s and 12 kHz CFO. It holds the start offset fixed per pair. The separate noiseless bracketing test recovers 500 ps with two different start offsets and a simulated 19.53 ppm linear drift. Physical comparisons should include known delays, swapped cables, gain changes, temperature and a moving reflector.
