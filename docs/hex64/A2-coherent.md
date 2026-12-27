# A2 — coherent simultaneous control is feasible with cheap ESP32s

Current acquisition decision is calibrated sequential TX. Preserve clock, synchronization and RF calibration interfaces for future simultaneous TX. [A15](A15-sequential-calibration.md) defines the current plan and supersedes simultaneous-TX-first recommendations below.


> **Status note:** The coherence, reference-distribution and hub guidance here still applies. The selected prototype is now the **C5 16-node desktop ring** with a separate 5.8 GHz patch and the full magnetic front end; the C3 64-node one-ring is the retained scale-up and A1b (60 mm / 56 mm PCB, 48 × 23) is historical. ESP-SDR is receive-focused; the 27 December update reports C5 raw receive I/Q up to 80 MS/s through an undocumented capture engine, but there is no open multi-node coherent C5 transmit/phase-reference stack. Mode switches and the reference interface still need measurement; raw I/Q does not make a switch coherent. The first raw-I/Q phase/clock bench now targets the C3 via [A18](A18-c3-iq-alignment-firmware.md). The local crystal supports normal USB-C operation but does **not** provide the array reference. See [A17](A17-ringlab-iq-software-backlog.md), [A12](A12-c5-desktop.md), [A11](A11-sawaiz-prototype.md) and [A1b-cad-renders.md](A1b-cad-renders.md).

This supersedes the earlier assumption that one ESP32 per node cannot be part of a coherent array. It can, with a shared clock/reference distribution and per-channel calibration. The existing ESPARGOS project demonstrates this with cheap Espressif chips.

## ESPARGOS One facts (checked 2026-12-27)

- **ESPARGOS One** is an 8-channel, phase-coherent 2.4 GHz array: **eight phase-synchronized ESP32 chips**, 8 dual-polarized patch antennas in a 4×2 grid, 60 mm (λ/2) spacing, 2.402–2.482 GHz. ([product page](https://espargos.net/espargos-one/))
- Reception: phase-coherent 802.11g/n/ax CSI and raw I/Q synchronized across 8 channels (low duty cycle). Bandwidth 20 MHz, 40 MHz with channel bonding.
- Transmission: I/Q waveform replay with **TX beamforming, high array gain and multiple simultaneous beams**; coherent TX/RX for radar — requires transmit authorization. ([product page](https://espargos.net/espargos-one/))
- A **reference signal input/output for coherent multi-array setups** is part of the hardware. Kits: Core Kit €350 excl. VAT (8 dual-pol antennas), 6×4 aperture €1,385 (24 dual-pol), 8×4 aperture €1,735 (32 dual-pol).
- The reference is a signal that reaches all sensors over paths of known length; calibration measures it per sensor and per frequency/mode. A shared clock keeps sensors in step, but radio chains still add different phases and delays. ([concepts](https://espargos.net/docs/concepts.html), [calibration](https://espargos.net/docs/calibration.html))
- **ESP-SDR** supports the **ESP32-C3** (plus original ESP32, C2/C5/C6/C61/H2/S2/S3/S31) with raw I/Q at 80/40/16 MS/s and native USB Serial/JTAG. The C5 capture is reported through an undocumented engine; sample rate is not sustained throughput or phase coherence. ([ESP-SDR](https://espargos.net/espsdr/), [esp-sdr chip table](https://github.com/ESPARGOS/esp-sdr), [A17](A17-ringlab-iq-software-backlog.md))
- Limitations: ESP-SDR receive is low duty cycle for most chips; ESPARGOS One uses SPI (~13.3 Mbit/s) and signal triggering, not continuous 80 MS/s streaming. ESPARGOS One firmware is currently closed source; coherent **transmit** implementation is not publicly provided (misuse/authorization concerns). ESP-SDR/SoapyESPSDR is receive-only open-source.

## What this means for A1

**The A1 front end (ESP32-C3 + 2-feed switch + dual-polarized patch) is compatible with a coherent array.** The BGS13SN8 is only the polarization/feed selector; the per-element phase and amplitude control comes from the ESP32's I/Q/baseband and a phase-coherent reference, not from the switch. ESPARGOS One also uses dual-polarized patch antennas and switches polarizations; the important new hardware is the reference distribution and calibration.

A1 therefore needs three additions before the ring is a coherent array:

1. **Reference distribution** to every module: REF input/output per module or per ring hub, with known-length traces; calibration per frequency and mode. The ring hub becomes the controller/reference/PoE/Ethernet node. Stacking rings must chain REF and clock with the same discipline as the ESPARGOS aperture kits.
2. **Common clock/reference distribution** (not necessarily a local crystal per node). The ESPARGOS approach uses a shared clock plus an RF reference; local 40 MHz crystals alone do not deliver common phase.
3. **Calibration and digital beamforming firmware**: CSI/reference calibration per channel; I/Q waveform replay for TX beamforming; simultaneous multi-beam control. Coherent TX is the hard/unreleased part — verify with the ESPARGOS team, get transmit authorization, or plan to implement it for the project's licensed test setup.

## Feedback on the A1 decisions

| Decision | Feedback |
|---|---|
| 4-layer flipped stack (patch B.Cu, GND In1, radio F.Cu, In2 clear only under patch) | **Keep.** It is the correct, cheap fix; no 6-layer needed for routing. |
| 52 mm housing / 48 mm PCB, radio in annulus | **Good direction.** Cost/area reduction is real; the Mag60D 59 mm tile is the placement precedent. Needs a real placement/DRC pass; 56/52 mm is the fallback. |
| BGS13SN8 SP3T, 2 feeds + CAL | **Good cost/failure choice and compatible with coherent ESP32 arrays.** It is a polarization switch, not a phase/amplitude control. Stock ~731 is the issue for >731 nodes; buy a reel/second source. |
| Two orthogonal slant feeds, radius 8 mm | **Good.** Matches the 2-feed architecture. For *simultaneous arbitrary polarization per element* you need two coherent channels per node; sequential H/V + software synthesis is likely enough for tomography. |
| Ring 48 nodes × 25 rows = 1,200, 793 mm | **Good balanced point.** The PSF already assumes coherent all-pairs processing. Simultaneous control does not reduce the FWHM below these values; it makes them realizable and adds array gain/beamforming. |
| Hub deferred | **It must not be deferred much longer if simultaneous control is the goal.** The hub is the reference/clock/controller/PoE/calibration node; A1's module needs a REF/control interface. Design the hub and REF distribution next, before finalizing the ring mechanics. |
| ESP32-C3 per node | **Supported by ESP-SDR** (unlike the earlier unverified assumption). For raw-I/Q streaming, S3/S31 have better throughput; for CSI/stepped-tone tomography, C3 is adequate and cheapest. |

## Aperture, resolution and simultaneous control

The PSF/trade numbers (e.g. 48×25 → 38.9 mm horizontal / 39.5 mm vertical) already assume coherent processing of all ordered TX/RX pairs and 81 tones. Independent simultaneous control does **not** change that diffraction-limited FWHM. It gives:

- **TX array gain and receive array gain** (coherent combining; tens of dB in principle for many elements) — the real lever for the weak-scatterer case: the P0 bead signal is ~67 dB below the direct field.
- **Multiple simultaneous beams and arbitrary illumination** (`H*w`), without stepping one transmitter at a time.
- **Faster acquisition / motion robustness** and MIMO degrees of freedom (orthogonal waveforms per element, virtual arrays).

Resolution still comes from **aperture, rows, bandwidth and SNR**; for static bench phantoms, sequential coherent measurement can capture the same channel matrix if phase is stable, but it cannot reproduce the N² coherent transmit power gain of simultaneous TX. The earlier PSF table is the ideal coherent limit, not a guarantee that a sequential, non-synchronized array will reach it.

## Better parts and alternatives

- **ESPARGOS One Core Kit (€350)**: buy one and use it as the bench reference for phase-coherent simultaneous control, calibration drift, TX beamforming and array-gain measurements. It is the fastest way to test whether the simultaneous-control gain justifies the added hub/reference complexity. For a single 48-node ring, six Core Kits (€2,100) are a coherent testbed, though their flat 4×2 geometry is not the final hex ring geometry.
- **ESP-SDR firmware** (open, receive) on ESP32-C3 or S3/S31; the ESPARGOS One reference-distribution/calibration method is the licensed reuse target. Verify ESPARGOS One's exact chip variant before assuming its firmware covers C3.
- **Analog per-element phase/amplitude parts are poor value** compared with digital baseband: LCSC lists pSemi **PE43711B-Z** digital step attenuator at ~$2.86 @30+ / ~$2.48 @100+ (one attenuator, no phase); Analog Devices **ADL5390** vector modulator at ~$5.4–14.4, and its published range is 20 MHz–2.4 GHz (band edge). One per element for 1,200 nodes is thousands of dollars plus LO distribution, versus using the ESP32's baseband I/Q once coherent. Use analog parts only if ESP32 I/Q cannot meet the bandwidth/dynamic-range requirement.
- **Central multi-channel SDR** (AD9361 2×2, FMComms5 4×4, ADRV9002/9009) gives coherent channels but at much higher cost/power; use for a 2–4 element bench comparison only, not for the 1,200-node ring.
- **Reference distribution** is the new non-recurring engineering cost. Consider a printed/backplane REF network per ring hub, with REF input/output between rings; the ESPARGOS One aperture kits show the scaling approach.

## Recommended staging

1. Buy one ESPARGOS One Core Kit; reproduce phase-coherent CSI, calibrate, measure phase drift over the scan time, and measure coherent TX beamforming/array gain (with authorization). Verify the 61st-harmonic/40 MHz clock interference question and the 2.4 GHz ISM EIRP/duty-cycle limits.
2. Prototype one **48-node ring layer** with A1-style modules (ESP32-C3, BGS13SN8, 31.1 mm dual-pol patch) and a ring hub that distributes clock/REF/PoE/control. Calibrate all 48 channels; compare measured PSF and beam gain to the scalar model.
3. Only then scale to 25 stacked rings (1,200 nodes) and a full coherent hub stack. The hub/REF architecture must be proven before the module PCB is released.

No KiCad A2 board has been generated yet; A1 remains an analytical/mechanical design. The existing A0/A1 files are unchanged apart from this note.

## Wi-Fi mode, SDR mode and the data plane

- **Time-sharing the same radio is possible; simultaneous use is not.** The ESP32-C3 has one 2.4 GHz RF chain and is half-duplex. ESP-SDR is a separate firmware/mode that bypasses the fixed-function Wi-Fi modem for raw I/Q capture; it is not normal Wi-Fi operation at the same time. ESPARGOS One supports phase-coherent Wi-Fi CSI and raw I/Q (and coherent TX with authorization), but its firmware is closed and coherent TX is not publicly released.
- **Mode switches break coherence.** Changing between modem/CSI and raw-I/Q, or switching channel/bandwidth/gain, resets PLL/AGC/modem state. The array must be re-referenced/recalibrated; it is not a seamless per-packet switch. Treat a mode/channel change as a new calibration segment.
- **Wi-Fi mode can itself be the sensing mode.** ESPARGOS One derives phase-coherent CSI from ordinary Wi-Fi packets; the CSI is the measurement, not the backhaul. That is more practical for a large array than raw 80 MS/s I/Q (raw I/Q is low-duty-cycle; ESPARGOS One moves it over SPI at ~13 Mbit/s).
- **Do not use the 1,200 node radios as the data backhaul.** At 2.4 GHz they share one CSMA/CA channel, are half-duplex, and need their RF chain for sensing. ESPARGOS One instead uses Ethernet/PoE (100BASE-TX, ~3.5 W per 8-channel array) for data, power and control. A ring hub should provide wired Ethernet/PoE plus the reference/clock distribution; an optional wireless gateway belongs at the hub on a separate radio/channel, not at every node.
- **Can the array also transmit data?** With a calibrated, phase-synchronized array and custom I/Q waveforms, coherent transmit beams are possible (ESPARGOS One demonstrates I/Q TX beamforming and multiple simultaneous beams for radar, subject to authorization). That is a custom waveform/protocol, not ordinary multi-node Wi-Fi. Array gain improves range/SNR, not aggregate capacity; the 2.4 GHz channel capacity is shared. Coherent EIRP can exceed ISM limits, and the ESPARGOS documentation explicitly requires transmit authorization.
- **A second band/radio is the clean way to separate data and sensing.** The ESP32-C5 (ESP-SDR supported) adds 5 GHz, but do not assume the same chip can sense on 2.4 GHz and carry data on 5 GHz simultaneously without verifying the RF chain. A separate hub gateway or wired Ethernet is the safer design.
