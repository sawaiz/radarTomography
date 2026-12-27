# A7 — frequency sweeping with ESPARGOS/ESP-SDR

Status: **documentation assessment, no hardware test yet.** The intent is to keep the fast Born-only experiments honest about what the real 2.4 GHz hardware can measure.

> **Follow-up:** the channelized plans (one HT20, 4 × HT20, one HT40 and 3 × HT40) were simulated on the A5 phantom in [A9](A9-frequency-sweep-multitx.md). The synthetic ideal and all four WiFi-like plans recover the phantom at about the same 5 mm NRMSE; extra channels gave only a small noise gain. The raw-IQ stepped sweep and hardware tests remain undone.

> **Geometry note:** the A9 simulations used the historical **A1b 48-node layer** and A5 phantom. The frequency/channel constraints apply generally, but the PSF/NRMSE numbers are not SAWAIZ 64-node geometry results.

## Short answer

Frequency changes are possible, but not as a seamless, phase-continuous, 1 MHz-spaced sweep that the ideal synthetic model currently assumes.

- **Native WiFi CSI** uses channelised 20 MHz or 40 MHz captures: channels 1–13 have centres 2.412–2.472 GHz. ESPARGOS reports 56 measured tones for HT20 and 114 for HT40, spaced at 312.5 kHz.
- **ESP-SDR raw I/Q** accepts whole-MHz tuning over 100–6000 MHz and its burst decoder can tune to arbitrary (off-WiFi-grid) frequencies. The ESP32-C3 vendor tests received from 1850 through 2650 MHz. Reception is low-duty and the open ESP-SDR path is receive-only.
- **Retuning invalidates the ESPARGOS calibration.** After a frequency/channel change, or after returning to an earlier frequency, the previously measured RF phase is not restored; calibration must be repeated. ESPARGOS' broadband IQ reference covers 2310–2640 MHz.
- A frequency sweep therefore means a **series of separately calibrated frequency/channel acquisitions**, not one continuous coherent sweep.

## Modes compared

| Mode | Tuning | Frequency samples per capture | Phase/calibration consequence |
|---|---|---|---|
| Native WiFi CSI, HT20 | Channel centre; 20 MHz wide | 56 tones at 312.5 kHz spacing | Recalibrate after a channel change |
| Native WiFi CSI, HT40 | Bonded 40 MHz channel | 114 tones | Recalibrate after a channel change; channel bonding required |
| Native WiFi, 4 non-overlapping HT20 channels | Channels 1, 5, 9, 13 (2.412, 2.432, 2.452, 2.472 GHz) | 4 × 56 = 224 tones, covering approximately 2.402–2.482 GHz | Four channel settings; each needs its own reference/calibration |
| Native WiFi, 3 overlapping HT40 channels | Bonded centres near 2.422, 2.442, 2.462 GHz | 3 × 114 tones, with overlap | Three channel settings; each needs its own reference/calibration |
| ESP-SDR raw I/Q, stepped | Arbitrary whole MHz; e.g. 81 × 1 MHz | One raw-IQ capture per step | Recalibrate every step; low-duty bursts; receive-only in the open path |

The four HT20 and three HT40 rows are suggested measurement plans, not quoted ESPARGOS commands. Exact channel pairing, regulatory limits and firmware support must be checked for the chosen board.

## What the ESPARGOS sources say

- ESPARGOS One is designed for 2.402–2.482 GHz; its native WiFi channels 1–13 have centres 2.412–2.472 GHz. Additional frequencies may be supported in I/Q mode. WiFi CSI bandwidth is 20 MHz, or 40 MHz via 802.11n HT40. [ESPARGOS One product page](https://espargos.net/espargos-one/)
- ESPARGOS' WiFi IQ receiver gives 56 measured tones for HT20 and 114 for HT40; the frequency offsets are relative to the channel centre. [WiFi IQ reception](https://espargos.net/docs/wifi-iq-reception.html)
- Retuning or changing channels invalidates the array calibration; returning to an earlier frequency does not restore the earlier RF phase. The calibration page states: “Retune, change the IQ capture path, sample rate or TX replay length” → recalibrate; “Return to an earlier frequency” → no calibration kept. [Calibration](https://espargos.net/docs/calibration.html)
- ESP-SDR exposes a `RANGE 100 6000 1` tuning range (any whole MHz) but warns that acceptance does not guarantee PLL lock; the measured ESP32-C3 reception in its October 2026 tests covered 1850 through 2650 MHz. The C3 capture rates are 80, 40 and 16 MS/s. DC calibration is remeasured at each new tuning frequency. [ESP-SDR receive controls](https://github.com/ESPARGOS/esp-sdr/blob/main/docs/rx-controls.md)
- ESP-SDR is the open-source raw-I/Q path; the ESPARGOS One coherent CSI/transmit firmware is closed. Coherent I/Q transmit requires transmit authorization. [ESPARGOS One](https://espargos.net/espargos-one/) · [ESP-SDR](https://github.com/ESPARGOS/esp-sdr)
- ESP32-C3 supports 20 and 40 MHz WiFi bandwidth at the silicon level ([Espressif ESP32-C3 datasheet](https://www.espressif.com/documentation/esp32-c3_datasheet_on.pdf)). That does not mean a phase-coherent CSI/TX stack for the 1,104-node ring exists; it still needs firmware, the shared clock/reference distribution and per-frequency calibration.

## Consequences for the Born-only test plan

The current 81-tone, 1 MHz-spaced Born datasets are an **ideal frequency plan**. They are useful as the upper bound and are much faster than EM, but they should not be read as a directly available ESPARGOS mode.

Before any EM work, run a Born-only frequency-plan comparison on the A5 weak phantom (the high-contrast torso is dominated by its resolution limit and hides frequency-plan effects):

1. **Ideal**: current 81 tones, 1 MHz spacing, 2.400–2.480 GHz, perfect per-frequency calibration.
2. **HT20-like**: four non-overlapping 20 MHz channels (1, 5, 9, 13), 56 tones each, calibrated separately.
3. **HT40-like**: three overlapping 40 MHz channels near 2.422/2.442/2.462 GHz, 114 tones each, calibrated separately.
4. **Raw-IQ stepped**: 81 × 1 MHz ESP-SDR-like steps, with recalibration and reduced duty per step.

Compare:

- per-channel PSF and reconstruction;
- data volume and acquisition time per channel;
- sensitivity to per-channel calibration errors;
- performance when only one 20 MHz channel is retained;
- whether the denser 312.5 kHz spacing provides any useful gain over 1 MHz spacing at the same total 80 MHz band.

The last point matters: changing from 81 tones spaced 1 MHz to many more subcarriers at 312.5 kHz does **not** increase total bandwidth, so it should not by itself improve diffraction-limited resolution. It may improve robustness and SNR, but it adds calibration/retuning overhead. Real resolution gains require more bandwidth, a larger aperture/more rows, or mechanical sampling — not simply more repeats or finer subcarrier spacing.

## Phase-reference requirement

Every frequency/channel step needs:

1. a shared clock and RF reference across the nodes;
2. a calibration at that frequency/channel;
3. a stored calibration snapshot or reference id per acquisition;
4. a known phase relation to the transmit source(s), not only per-node receive calibration.

The A1b local-crystal fallback cannot provide this. A frequency-sweeping coherent array needs the hub/backplane reference distribution, or a private keyed reference harness. This is beyond the current A1b active board; it is a hub/array-level requirement.

## Not yet tested

- No ESPARGOS hardware has been purchased or measured for this project.
- The frequency plans above have not yet been simulated; this note only establishes the hardware constraints and the proposed Born-first comparison.
- A real sweep must also respect the 2.4 GHz national regulatory requirements, EIRP, duty cycle and amateur-radio licence conditions.
