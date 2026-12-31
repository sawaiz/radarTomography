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
