# Two C3s · one-shot IQ verification

## What works

The dedicated **c3-iq-tx** firmware has a serial upload and a bounded C3 DAC trigger. The single-board bench reported DAC completion at the expected duration to within about 1 µs at 40 and 80 MS/s in [842d8ae](https://github.com/sawaiz/radarTomography/commit/842d8ae). This establishes an engine timing indication. A separate receiver still needs to confirm RF output, center frequency, gain, I/Q order, spectral image, bandwidth, and phase repeatability.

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
* The host tests exercise the real command parser with mock registers and a simulated receiver. Run `.venv/bin/python firmware/c3_iq_align/tests/test_iqtx.py`. Hardware validation is still pending.

## USB frame experiment

One shielded trial used a C3 source and two C3 receivers without GPIO. The optional [USB patch](usb-sof.patch) applies **after** esp-sdr-c3-iqalign.patch in the pinned ESP-SDR checkout. Build the dedicated c3-iq-tx and c3-rx variants as above. Neither the patch nor the host script is required for normal rotation.

The [USB host](usb_chirp.py) checks identities and frame counters, verifies a 3,200-word upload, then arms both receivers for a future USB start-of-frame index. Devices must see the same USB frame numbering. Sequential counter queries can flag obvious mismatches but do not prove that the local edges coincide. RX starts near the selected frame. TX waits 400 µs after observing that frame before the final checks and RF setup. The capture is 1,023.75 µs at 16 MS/s. The firmware rejects stale frame requests, bounds the wait and rechecks the upload before enabling TX.

The default mode requests a background capture and disarms the upload. A separate explicit --play-once option requests one attempt. No retries occur after a play command. Use only in an isolated shielded RF setup. Peak 24 is a digital amplitude code, not a calibrated output power. Never infer a transmitted spectrum from a completion bit.

| 2,437 MHz experiment | Receiver 1 | Receiver 2 |
|---|---:|---:|
| Background peak normalized correlation | 0.0937 | 0.0985 |
| Replay peak normalized correlation | 0.0964 | 0.0938 |

One up/down sweep of 10 MHz over 80 µs was requested at 40 MS/s. The DAC reported 81 µs. Both receivers returned complete CRC-checked captures at stable gain 44 with no clipping. The [offline screen](check_usb_chirp.py) reconstructs the quantized reference and searches the full recording at offsets from −200 to +200 kHz in 5 kHz steps. Correlation is amplitude, not squared power. The peaks were no stronger as a pair than background, and occurred at inconsistent lags. Conjugation and half/double durations produced similarly inconclusive results. [Search outputs](../../docs/console/usb-chirp.json)

This single trial cannot distinguish a missed window from low power, a different center frequency or incorrect DAC routing or format. The experiment ended with all three rotation images restored and verified. For the next hardware investigation, first measure the RF output and timing with an independent triggered receiver or analyzer.

To repeat the analysis without transmitting, use the saved capture folders.

```sh
.venv/bin/python firmware/c3_iq_align/check_usb_chirp.py build/three-usb/sofControl02 build/three-usb/sofSingle01
```
