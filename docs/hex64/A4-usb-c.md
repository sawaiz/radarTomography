# A4 — USB-C data and the optional phase-reference lines

> **Status note:** A1b implements normal USB 2.0 power/data on a rear-face USB-C port whose mating axis is tangent to the ring, plus the local 40 MHz crystal fallback. The private clock/RF-pilot interface was removed pending the hub/backplane reference distribution; the fallback and coherent-mode rules below still apply. See [A1b-cad-renders.md](A1b-cad-renders.md).

Two different things must not be confused:

1. **Phase/measurement data** (CSI, I/Q samples, calibration coefficients, control, IMU/mic data) is digital data. Send it over **standard USB 2.0 D+/D-**. It works with normal USB-C cables and hosts. ESP32-C3 has native USB Serial/JTAG (full speed, 12 Mbit/s) and can enumerate as CDC-ACM; a USB 2.0 hub at the ring hub can aggregate the modules. At 12 Mbit/s, a 10-minute slot per node is ample for CSI/phase data. Raw 80 MS/s I/Q cannot be streamed over USB-C FS; use CSI/stepped-tone or on-node buffering.
2. **Phase reference / clock** is not data. A phase-coherent array needs a physical reference (40 MHz LVDS/clock and/or RF reference/trigger) distributed with controlled delay. It cannot be reconstructed from ordinary USB packets.

## Pinout for a module USB-C that is a normal USB 2.0 device

| USB-C pin(s) | Use | Normal-USB-C compatible |
|---|---|---|
| VBUS, GND | 5 V power and return | yes |
| CC1, CC2 | 5.1 kΩ Rd each to GND (UFP, 5 V sink) | yes |
| D+/D- (A6/A7 and B6/B7, tied as USB-C requires) | USB 2.0 data: CSI/phase, control, IMU/mic | yes |
| SBU1, SBU2 | optional custom reference/trigger/I2C sideband | **not guaranteed** in all cables; USB 2.0-only cables may omit them |
| TX/RX SuperSpeed pairs | optional custom 40 MHz LVDS/reference in a private harness | **not safe with normal USB 3.x cables/hosts**; host may drive/probe them; orientation swaps pairs |
| VCONN | do not use | reserved |

The connector should be 16-pin or full-featured if the SBU/SS lines are to be offered; populate full-featured only for the coherent harness variant if cost matters. All external lines need ESD protection. D+/D- must be routed as a 90 Ω differential pair; CC resistors are 5.1 kΩ to GND (the earlier P3 board used 5k1).

## Optional coherent mode and fallback

- Put the 40 MHz LVDS/reference and trigger on a **keyed private harness** using the spare pairs; the earlier Mag60D/Controller mapping (40 MHz LVDS + balanced RF pilot over USB-C form factor) is exactly this. It is not a normal USB-C cable: label it, key it and never connect ordinary devices to the custom pins.
- **Fallback:** the module must still enumerate and operate as a USB 2.0 device with a normal USB-C cable. Detect whether the reference is present (a reference-receiver lock/sense bit, or a loopback/sense line on the spare pair). If missing, the hub marks the node as non-coherent: it can still take CSI/data, but coherent TX/beamforming is disabled; use software calibration or a local clock. Do not silently assume phase coherence.
- USB-C is reversible: SBU1/SBU2 and TX/RX pairs swap on a flip. A custom reference on those pins needs an orientation detector (CC1/CC2) and a mux/crossbar, or a keyed connector with one allowed orientation. D+/D- are already orientation-safe; VBUS/GND are. This is another reason to keep standard data on D+/D- and the reference on a separate keyed connector/backplane.
- **Per-node USB-C vs hub USB-C:** 1,200 USB-C receptacles (C5184243, ~$0.68–0.77 each at LCSC) add ~$800–930 plus cables/hubs; a USB-C at each ring hub (or one host link) feeding a backplane/pogo to modules is cheaper. If per-node USB-C is desired for bench/programming, use it as a normal USB 2.0 port; keep the reference distribution on the hub/backplane.
- Data rate: USB 2.0 full speed (12 Mbit/s) is enough for CSI/phase/control per node and for the ring hub aggregation with the 10-minute backhaul budget. It is not enough for continuous raw I/Q at 80 MS/s; use CSI or burst buffering.

## Recommended configuration

- **Module USB-C (optional):** normal USB 2.0 device; VBUS/GND, CC 5.1 kΩ, D+/D- to the ESP32-C3; no reliance on SBU/SS.
- **Ring hub:** USB-C or USB 2.0 hub to the host; USB-C power; backplane/pogo to modules for power, data and the phase reference/clock.
- **Coherent reference:** dedicated REF/clock distribution on the hub/backplane (or keyed private harness); SBU/SS may be used only as an optional private extension with orientation handling and presence detection.
- **Fallback behaviour:** normal USB-C cable → power + USB 2.0 data + non-coherent operation; private/keyed harness → power + USB 2.0 data + coherent reference. The hub/software must report which mode is active.

## USB Full-Speed budget for 100 ms of IQ

ESP-SDR raw-I/Q words are 32 bits (10-bit I, 10-bit Q, gain/AGC bits). The ESP-SDR page states 80 MSa/s writes **2,560 Mbit/s** into SRAM and that offload links are far slower: UART ~3 Mbit/s, SPI ~13.3 Mbit/s; continuous high-speed IQ needs the ESP32-S31 over high-speed USB/GbE (20/40 MSa/s). ([ESP-SDR](https://espargos.net/espsdr/))

| IQ format | 100 ms at 80 MSa/s | Best-case 12 Mbit/s transfer | Max capture in 900 ms at 12 Mbit/s |
|---|---:|---:|---:|
| 32-bit word (ESP-SDR) | 32 MB = 256 Mbit | 21.3 s | 4.2 ms |
| 20-bit (10 I + 10 Q) | 20 MB = 160 Mbit | 13.3 s | 6.75 ms |
| 16-bit (8 I + 8 Q) | 16 MB = 128 Mbit | 10.7 s | 8.4 ms |

- A 900 ms slot at 12 Mbit/s carries 10.8 Mbit = 1.35 MB, not 32 MB. The proposal is short by ~24× for 32-bit words.
- The ESP32-C3 has ~400 KB SRAM; 32 MB cannot be buffered before transfer. The capture must be short enough to fit SRAM, or streamed at 2.56 Gbit/s (not possible over USB FS).
- 12 Mbit/s is the USB Full-Speed signaling rate; real bulk throughput is lower. ESP32-C3 native USB is Full Speed. ESPARGOS One gets I/Q off-chip over SPI at ~13.3 Mbit/s.
- If "80 MB" meant **80 Mbit/s acquisition** (not 80 MSa/s), 100 ms is 8 Mbit and 900 ms at 12 Mbit/s is 10.8 Mbit: it fits only with good throughput/overhead; at ~8 Mbit/s usable it is marginal.
- Over a 10-minute backhaul slot, 32 MB would take ~21 s at 12 Mbit/s (best case), so the *transfer* fits; the capture buffer and the 1,200-node total (38.4 GB per 100 ms frame at 32-bit) do not.
- Practical alternatives: CSI/stepped-tone phase data (small), on-node range/FFT/compression, or decimated IQ on ESP32-S3 (continuous decimated I/Q over USB, 15.625–250 kSa/s). A 100 ms capture at 250 kSa/s × 32 bits = 100 kB, which fits SRAM and transfers in ~0.07 s at 12 Mbit/s.
