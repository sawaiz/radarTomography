# Three stock C3 boards rotating through TX and RX

Flash the same **c3-rotate** image to A, B and C. Each board uses one chip antenna and a USB data cable. No antenna switch, additional access point, shared GPIO or fixture transmitter is used. The rotation image boots idle and accepts only the rotation protocol. The separate c3-rx image still supports the older receive-only diagnostics.

| Turn | Sender | First receiver | Second receiver | Difference |
|---|---|---|---|---|
| 1 | A | B | C | C − B |
| 2 | B | A | C | C − A |
| 3 | C | A | B | B − A |

## Build and run

Use the [pinned ESP-SDR checkout, ESP-DSP submodule and patch](README.md#apply-and-build-on-c3) with ESP-IDF 6.2. From that patched checkout, set RING to the radarTomography repository. Back up any firmware you need before flashing. Repeat the flash command for each board. Use the correct port in place of PORT_A.

```sh
BENCH_ROLES=c3-rotate bash "$RING/firmware/c3_iq_align/build_bench.sh"
idf.py -B build-rotate -p PORT_A flash
```

Alternatively, flash the verified merged c3-rotate.bin at offset 0 with esptool. This overwrites the bootloader and partition table. Close serial monitors. From the radarTomography root, use Python with NumPy, SciPy and pyserial.

```sh
python firmware/c3_iq_align/tests/test_rotate.py
python firmware/c3_iq_align/pull_c3_bench.py --list-ports
python firmware/c3_iq_align/rotate_c3.py --ports PORT_A PORT_B PORT_C \
  --rounds 1 --gain 42 --output build/rotation/smoke
```

A successful round writes six CRC-checked raw captures, three slot.json files and session.json. Each .raw contains 16,380 little-endian 32-bit C3 words. The second receiver minus the first is reported in every valid slot. Outputs include device identifiers, so keep them local. A failed slot is marked invalid and the program exits nonzero. Use a new directory for each run.

Keep the boards stationary in a triangle and secure the USB cables. Start with ten empty rounds, then an object and another empty block, changing only the output directory and scene. Compare the amplitude change against empty-to-empty variability. Check how many slots pass. With at least two valid turns per sender the session reports sample standard deviations and circular phase concentration (0 dispersed, 1 tightly grouped). Expect phase to change on reboot. Verify that a change repeats after removing and replacing the object before using it for imaging.

## Timing and interpretation

1. The host checks station MACs and requires both RX acknowledgments before TX. A normal [ESP-NOW](https://docs.espressif.com/projects/esp-idf/en/stable/esp32c3/api-reference/network/esp_now.html) broadcast on channel 1 carries a fresh slot token. Each observer checks the source and token. The sender requests 802.11g 6 Mb/s with a maximum power setting of 8 quarter-dBm units.
2. The marker opens a coarse window. TX requests one more broadcast 20 ms after its send callback. Each observer switches to manual-gain direct IQ and targets 19.6 ms after its marker callback. The 16 MS/s buffer spans about 1.024 ms. Channel contention and callback latency can cause a miss. Both USB streams drain concurrently. Boards restart between turns so the next sender begins with a clean Wi-Fi PHY.
3. The host searches raw IQ over carrier offsets, then jointly refines fractional lag and frequency using the [legacy long training field](https://www.mathworks.com/help/wlan/ref/wlanlltf.html). The coherent fit gives phase at the fitted training-field start and amplitude in ADC units. The outer two tones are excluded from the model at this sample rate. Strong multipath can shift the fitted peak. The host rejects clipping, changing gain, weak or ambiguous fits and poorly correlated payloads. Payload correlation is a consistency check. It does not decode the pilot or guarantee identity on a busy channel.
4. The reported local lag includes capture-start skew. Phase includes independent local oscillators and receive-chain offsets. Neither quantity alone gives absolute propagation time, distance or calibrated phase. Restarting deliberately breaks phase continuity between turns. Do not coherently add slots without a separate reference. The first experiment measures repeatability and shared-packet acquisition.

If marker timeouts occur, check separation, channel traffic and board identity. If the pilot is missing, inspect the raw envelope for a truncated packet and check channel congestion. Lower gain for clipping. Keep the raw files from rejected slots for diagnosis. A disconnected or renumbered USB port may require a new run.

Chimera compiled and merged the image. Host tests exercise a complete mocked rotation, independent synthetic ADC inputs, rejected captures, circular statistics and arm failure. Physical packet reception, gain, phase stability and timing accuracy remain unverified.
