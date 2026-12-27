# RingLab • 27 December 2026

Continuation of RingLab_conversation.zip. Earlier exchanges follow the previous export’s condensed format. User messages are preserved, assistant replies summarized with corrections incorporated. The final exchange after the phase-kit update is transcribed below. The attached phase-kit is unchanged.

## Processor and memory

**User** — main diffrences between hf4 and hr8k , on the hr8 how long can we buffer the full iq samples? check the options from jlcpcb and look at basic chips too. https://chatgpt.com/c/6b30d070-d150-83eb-ae70-abd3f7bb1cc1

**Discussion** — Prefer ESP32-C5HR8 v1.2 (C54951940) with 8 MiB PSRAM and external W25Q128JVSIQ 16 MiB flash, previously listed as JLC Basic. HF4 (C54951939) has 4 MiB integrated flash and no PSRAM. Historical budget about $5.23 per HR8 node for processor and flash. Verify current quotes.

**User** — how much ram is there otherwise?

**Discussion** — 384 KiB SRAM plus 16 KiB low-power SRAM. Usable memory depends on firmware and radio bank reservation.

**User** — would the longer measurement memeory be able to help look up sweeps and improve timing, what are the timiming limits left?

**Discussion** — Keep individual measurements and reference packets for retrospective drift fitting. Distinguish event alignment, sample timing and carrier phase. Buffering cannot recover discarded phase or eliminate random PLL resets.

## Control and readout

**User** — will the device be able to get over the air updates in a listening mode?

**Discussion** — Proposed signed broadcast updates with numbered fragments, redundant transmission or USB feedback, inactive partition, verification and rollback. Requires listening on the correct channel and switching out of raw acquisition.

**User** — possible to do broadcast, but also talk to specific recivers

**Discussion** — ESP-NOW broadcast with logical node and layer IDs, scheduled replies and preloaded sweep plans. Authenticate commands. USB for bulk readout.

**User** — how vlong would it take for 64 nodes to send thier entire psram of data serialailly, how short would that be fora  80msps capture?

**Discussion** — 64 × 8 MiB = 512 MiB. Sequential 0.8 MB/s readout takes 671 s. For 7 MiB usable per node, 448 MiB takes 587 s. At 80 MS/s, 7 MiB represents 22.94 ms of 32-bit words or 36.70 ms packed 10+10 bits. These are storage equivalents only. Hardware capture uses internal SRAM.

**User** — what is the max wifispeed of c5?

**Discussion** — 150 Mbit/s peak PHY in 40 MHz 802.11n. Earlier planning estimates used 30–64 Mbit/s UDP, about 143–67 s for 512 MiB on one shared channel.

## Radio and hardware

**User** — Are there existing WiFi sdr chips, likely
Hard to compete with esp

**Discussion** — ESPARGOS ESP-SDR demonstrates C5 raw I/Q snapshots up to 80 MS/s via an undocumented capture engine. Distinguish sample rate from analog bandwidth and sustained throughput. Alternatives discussed included Nexmon and FPGA-based OpenWiFi.

**User** — Could raw iq provide phase information for ps timing calibration. Can the oscillators be offset to dun slower and faster or software calibration.

**Discussion** — Fit unwrapped phase versus time, rotate complex samples and resample for clock skew. Prefer free-running crystals and software reference tracking. Natural frequency differences allow equivalent-time experiments with repeatable signals. A simultaneous pilot can cancel common RX phase subject to path calibration.

**User** — What is the best option for the most stable 40mhz crystal

**Discussion** — Important C3-to-C5 correction. Use 48 MHz. Proposed TST TZ3639A C2961681, 8.8 pF load, 22 Ω ESR. Initial 12 pF C0G capacitors assume 2.8 pF parasitics. Tune on assembled boards. Short-term phase noise is separate from ppm tolerance.

**User** — Make sure all the components match like the crystal. Hbridge, etc…

**Discussion** — C5 USB GPIO13 D− and GPIO14 D+, boot GPIO28 with GPIO27 strap checked. Flash SOP-8 208 mil. AP2112K 600 mA has limited margin. Check thermal dissipation. Earlier SKY13418 control levels incompatible with direct 3.3 V. No final schematic sign-off.

**User** — Standard crystal is good. We switched to the 2 port for both 2.4 and 5.6 ghz. Hbridge for magnetic coils and recivers, in other design.

**Discussion** — H-bridge belongs to separate magnetic instrument. C5 ANT_2G pin 42, ANT_5G pin 48. Two polarization feeds per band would use two SPDTs. Two total dual-band feeds would use a diplexer and one SPDT. Confirm physical interpretation before layout.

## Field imaging and calibration

**User** — Would this also be able to see rf fields?

**User** — Continued

**Discussion** — Directly measure antenna responses at the boundary. Reconstruct interior fields with a calibrated forward model. At 60 mm pitch, 2.4 GHz meets half-wavelength spacing, 5.6 GHz does not. Three indexed positions separated by 1.875° yield 192 virtual positions for static repeatable fields.

**User** — Could reflecting off a known distance cover provide calibration info too?

**Discussion** — Conductive reference plane, central cylinder or sphere and empty-ring measurements. For normal reflection 0.1 mm displacement changes the path by 0.2 mm or 0.667 ps. Model near-field loading.

**User** — A PCB with 3d printed spacers providing the ability to recalibrate, being unable to tx and rx might be an issue. Even with the iq

**Discussion** — Use bistatic TX and RX on neighbouring nodes. Prototype a shared copper reflector with indexed spacers, initially 30/40/50 mm. Seven modules give 42 directed pairs. A switched scatterer could permit lock-in detection against direct coupling.

## Waveform generation

**User** — How is transmission done with the esp, WiFi packets yet, but arbitrarily possible since we have native control of the radio?

**Discussion** — Custom Wi-Fi frames still use the fixed PHY. CW is available in test firmware. Wi-Fi training fields provide known excitation. Subsequent research identified arbitrary playback.

**User** — Look at the esp-sdr source and esp idf for the C5, can we figure out how to do arbitrary iq transmission ourselves?

**Discussion** — ZSDR reports C5 hardware replay of 16,383 words at 40 or 80 MS/s, about 410 or 205 µs of unique waveform. Hardware repetition avoids CPU restart gaps. This does not establish phase continuity across direction changes.

**User** — Look at the ZSDR source for the C5, how much work would it be to port the arbitrary IQ transmission to ESP-IDF and integrate it with ESP-SDR? It can do chirps like Lora?

**Discussion** — Estimated 3–5 days for a prototype, 2–3 weeks for integration. Dependencies include vendor RF test library, SRAM bank ownership, Zephyr primitives and radio lifecycle. ZSDR includes a LoRa waveform generator. Complete C5 packet interoperability unverified. Review GPL and vendor licenses.

**User** — How could two devices with chirps offset or in opposite directions also measure and compensate for phase?

**Discussion** — For slope k, dechirped frequencies Δf ∓ kτ separate clock frequency error from apparent delay. Try two 100 µs sweeps spanning 20 MHz, 8,000 samples at 40 MS/s. Reciprocal A–B–A interpolation requires stable hardware phase and unwrapping. Carrier phase yields fine differential precision with whole-cycle ambiguity.

**User** — Check the ZSDR and ESP-SDR source to see if the PLL stays locked when switching between TX and RX on the C5. Could we keep it running to preserve phase? What is the resolution of 1ps accuracy?

**Discussion** — ZSDR replay shutdown calls zsdr_tx_chain_off then zsdr_retune. RX resume permits a separate no-retune path. Vendor TX initialization may still reprogram the LO. No confirmed C5 lock flag. One picosecond equals 0.2998 mm one-way or 0.1499 mm normal reflector displacement, not imaging resolution.

**User** — Can you implement the phase preserving TX/RX switching in ESP-SDR for the C5

**Discussion** — See phase-kit/README.md. Experimental RX → TX → RX patch at 2412 MHz. IDLE, FULL and HOLD modes with paired captures. Host tests passed. No ESP-IDF compile or bench validation. HOLD avoids one explicit retune when possible. The new reverse-direction test below is a proposal only.

## Since the phase-kit update • transcript

**User** — The way to test would be to tx, switch, and return to tx and see if the phase changed?

**Assistant**

Exactly. **TX → RX → TX is the cleaner experiment for determining whether the transmitter preserves carrier phase.** It also avoids uncertainty in the C5's receiver capture trigger timing.

I would use two C5 devices, with one continuously observing the other.

## 1. Experimental setup

```mermaid
flowchart LR
    A[Device A<br/>TX → RX → TX] -->|Attenuated RF| B[Device B<br/>Continuous RX]
    B --> C[Raw I/Q analysis]
```

Device A transmits a single-frequency carrier, switches into receive mode for a known interval, then resumes transmitting at the same frequency.

Device B records the entire sequence without changing its receiver configuration.

## 2. Expected measurement

| Interval | Device A | Device B |
|---|---|---|
| 0–50 µs | Transmitting | Recording |
| 50–150 µs | Receiving | Recording |
| 150–200 µs | Transmitting | Recording |

These are initial timing targets, subject to measured switching latency.

At 80 MS/s, this experiment requires 16,000 complex samples, fitting within a 16,383-sample buffer if both transitions fit within the allotted interval.

## 3. Measuring the phase discontinuity

The two independent crystals will naturally produce a continuously rotating phase difference.

We fit the observed phase before switching:

\[
\phi_1(t)=2\pi\Delta f t+\phi_0
\]

Then extrapolate what the phase should have been when transmission resumes.

\[
\Delta\phi=
\operatorname{wrap}\left[
\phi_{\mathrm{measured}}(t_2)
-\phi_{\mathrm{predicted}}(t_2)
\right]
\]

This directly measures the effective phase discontinuity, including any PLL, mixer or digital waveform restart effects.

If we transmit a carrier at the LO frequency, we also avoid introducing an arbitrary phase offset from restarting a digitally generated waveform.

## 4. Repeat with progressively more aggressive switching

| Test | Switching sequence | What it establishes |
|---|---|---|
| A | Continuous TX | Measurement noise floor |
| B | Stop DAC playback → restart | Digital playback phase stability |
| C | Disable PA → enable PA | PA phase stability |
| D | TX → idle → TX | Transmitter power gating |
| E | TX → RX → TX without retuning | Desired operating mode |
| F | TX → full retune → TX | PLL reinitialization behaviour |
| G | TX → different frequency → original frequency | Frequency-hopping phase repeatability |

This would isolate exactly which operation destroys phase coherence, wherever the hardware permits independent control.

## 5. What the results would mean

Repeat each experiment 10,000 times and plot a circular histogram of the residual phase.

| Result | Interpretation |
|---|---|
| 0° ± 1° | Excellent phase preservation |
| 37° ± 1° | Deterministic offset, software correctable |
| 0° or 180° | Possible divider ambiguity |
| Four discrete 90° states | Possible quadrature ambiguity |
| Uniformly random phase | Effective phase coherence lost |

## 6. Required measurement accuracy

| Residual phase RMS | Timing at 2.4 GHz | Timing at 5.6 GHz |
|---:|---:|---:|
| 5° | 5.79 ps | 2.48 ps |
| 2° | 2.31 ps | 992 fs |
| 1° | 1.16 ps | 496 fs |
| 0.5° | 579 fs | 248 fs |
| 0.1° | 116 fs | 49.6 fs |

I would also vary the RX dwell time from 10 µs to 100 ms. That would distinguish instantaneous switching errors from accumulated oscillator drift. Longer intervals would require continuous acquisition or another phase-coherent reference.

**This is the experiment I would prioritize over the RX → TX → RX test currently implemented in the patch.** Both are valuable, but your proposed sequence lets us observe the transmitter's phase continuity directly against an uninterrupted external receiver. It requires only two boards and no synchronized clocks between them, provided the receiver maintains coherence throughout the measurement.

---

**Export note** — Confirm the observer's actual RX capture depth independently of the 16,383-word TX replay limit. The example timing and histogram values are hypothetical.

## Source projects discussed

- https://github.com/ESPARGOS/esp-sdr
- https://github.com/cyber-murmel/zsdr
- https://github.com/cyber-murmel/zsdr/blob/main/doc/samples/transmit.md
- https://github.com/espressif/esp-idf
