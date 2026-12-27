# A8 — capture timing, repeat rate and a moving torso

Status: **planning model; not a measured ESPARGOS benchmark and not simulated yet.** The packet-rate envelope below is intentionally broad and should be replaced by a `speedtest` measurement on the actual hardware.

> **Current geometry note:** the tables below use the historical 48-node A1b layer and 1,104-node ring. The selected **C5 16-node desktop** timing is in [A12](A12-c5-desktop.md): 0.032–0.16 s for one channel/one polarisation, 0.128–0.64 s for four polarisation combinations, and 0.512–2.56 s for 4 × HT20 with four polarisations. The C3 64-node one-ring timing is in [A11](A11-sawaiz-prototype.md). The motion physics is unchanged.

## 1. Capture units

“Capture” has to be defined before it has a duration. A 1,104-node full matrix is not one simultaneous snapshotted frame.

1. **Packet snapshot:** one transmitter sends one Wi-Fi packet; all other nodes receive the same packet and estimate CSI simultaneously. The 20 or 40 MHz packet contains its whole channel estimate (56 or 114 measured tones). This is the only genuinely “global shutter” unit in the current half-duplex architecture.
2. **Channel frame:** every node takes its turn as transmitter. A full matrix at one WiFi channel is therefore N ordered transmissions, not one. With one radio chain per node, a transmitting node cannot receive at the same time.
3. **Wideband frame:** repeat the channel frame over 4 × HT20 channels (1, 5, 9, 13) or 3 × overlapping HT40 channels to cover approximately 2.402–2.482 GHz. Each channel change also requires re-calibration.
4. **3-D frame:** repeat the wideband channel frame over 23 rows (1,104 nodes).

Sensor half-duplex operation and the transmit/receive combinations are stated in the [ESPARGOS One manual](https://espargos.net/espargos-one/espargos-one-manual.pdf). The eight-sensor array is not an all-node full-duplex matrix imager.

## 2. Timing model

Let `p_slot` be the sustained rate at which the array can complete one transmit slot: schedule one node to transmit a packet, have all other nodes receive it, move the resulting CSI to the hub, and switch to the next transmitter. Then

`T_matrix = N_TX * (1 / p_slot)` for one channel and one polarization.

For planning, use **100–500 transmit slots/s** (`T_slot = 2–10 ms`). The ESPARGOS WiFi IQ receiver exposes a 1–500 packets/s per-sensor cap; the native CSI side has a [`speedtest` demo](https://github.com/ESPARGOS/pyespargos/tree/main/demos/wifi/speedtest) to measure the real rate. ESPARGOS does not publish a guaranteed native-CSI packet rate, so 100–500 slots/s is an envelope, not a specification. TX-role switching, packet scheduling and the hub backhaul may make it slower.

| Unit (one polarization) | 48-node one layer | 1,104-node full ring |
|---|---:|---:|
| One packet snapshot (all RX for one TX) | 2–10 ms | 2–10 ms |
| Full matrix, one 20/40 MHz channel | 0.096–0.48 s | 2.2–11 s |
| Full matrix, both polarizations (sequential) | 0.19–0.96 s | 4.4–22 s |
| Full matrix, 4 × HT20 covering ~80 MHz | 0.38–1.9 s | 8.8–44 s |
| Full matrix, 4 × HT20, both polarizations | 0.77–3.8 s | 17.6–88 s |
| Full matrix, 3 × HT40 covering ~80 MHz | 0.29–1.4 s | 6.6–33 s |

The reciprocal is the best-case repeat rate:

| Frame | 48-node layer | 1,104-node ring |
|---|---:|---:|
| One channel, one polarization | 2.1–10.4 Hz | 0.091–0.45 Hz |
| One channel, both polarizations | 1.0–5.2 Hz | 0.045–0.23 Hz |
| 4 × HT20, one polarization | 0.52–2.6 Hz | 0.023–0.11 Hz |
| 4 × HT20, both polarizations | 0.26–1.3 Hz | 0.011–0.057 Hz |

These are optimistic and exclude:

- TX-role switching and scheduling overhead;
- channel-change and re-calibration time;
- any time to average repeated captures;
- hub/backplane transport.

The **data transport** is its own limit. At complex32 (8 bytes per CSI value), all ordered pairs for one 114-tone channel use about 2.06 MB for the 48-node layer and about **1.11 GB for the 1,104-node ring**; the 4 × HT20 case is about 4.04 MB and **2.18 GB** respectively per polarization. A shared 100 Mbit/s link would need ~89 s for 1.11 GB, while 1 Gbit/s is ~9 s. With two polarizations these double. The A1b hub/backhaul is not designed yet, so network throughput could dominate a large scan.

### What “global shutter” can mean here

- **Global RX per packet:** yes. All receiving nodes measure the same packet; the 20/40 MHz tones are simultaneous within that packet.
- **Global full matrix:** no. With one half-duplex radio per node, TX must be sequential unless you use a separate RX aperture or a block of simultaneous phase-coherent transmitters and orthogonal codes. ESPARGOS One’s manual states that sensors are half-duplex and that separate sensors are needed to receive while transmitting. A 1,104-node full-matrix global shutter is not a current A1b capability.
- **Global frequency sweep:** no. Native CSI is channelised and 4 × HT20 or 3 × HT40 requires sequential channel captures and re-calibration.

A separate TX/RX aperture could in principle capture the TX-to-RX cross-links synchronously (ESPARGOS One’s IQ mode supports simultaneous phase-coherent transmitters, but separate sensors receive). That is a different, bistatic architecture; it does not recover the within-TX or within-RX pairs in the same snapshot, and it is not the current one-ring A1b design.

## 3. Motion model

For a radial target displacement `d`, the one-way path changes by approximately `d` and the round trip by `2d`. At 2.44 GHz, `lambda = 122.9 mm`, so the round-trip phase change is

`Delta phi ≈ 4 pi d / lambda`.

| Displacement | Round-trip phase at 2.44 GHz |
|---:|---:|
| 0.3 mm (heartbeat-scale surface motion) | 0.031 rad ≈ 1.8° |
| 1 mm | 0.102 rad ≈ 5.9° |
| 5 mm (respiratory chest-wall motion) | 0.511 rad ≈ 29° |
| 10 mm | 1.02 rad ≈ 59° |

Typical resting breathing is roughly 0.2–0.3 Hz with 5–10 mm chest-wall excursion; heartbeat is roughly 1 Hz with sub-millimetre surface motion (these are order-of-magnitude physiological numbers, not subject-specific measurements).

Consequences for the timing model:

- A 48-node, one-channel frame (0.1–0.5 s) is short compared with a 3–5 s breath, but still spans a substantial fraction of the cardiac cycle.
- A 48-node, 4 × HT20 frame (0.4–1.9 s) spans a significant fraction of a breath. The array cannot assume a frozen torso over that frame.
- A full 1,104-node, 4 × HT20 frame (9–44 s) spans several breaths. A static full-ring reconstruction over this interval will contain motion-induced phase errors, unless it is gated, segmented by rows, or reconstructed motion-resolved.
- The per-packet global RX snapshot freezes the torso for that packet; it does not freeze the torso between TX slots or between frequency channels. The frame is a rolling acquisition.

## 4. Super-resolution and standing waves

### Rigid sub-pixel motion does not add resolution

In the linearised Born model, a rigid translation of the object by `Delta r` multiplies its spatial spectrum by a phase ramp. It changes the phase of the measured data but does not create new spatial-frequency support. The array still samples the same k-space annuli, and the 32.2 mm single-layer PSF remains the resolution limit. Our reconstruction grid is already 5 mm, much finer than the 32.2 mm PSF, so this is not a pixel-sampling limitation that sub-pixel shifts could overcome.

Multiple small shifts can still be useful for:

- **noise averaging** after motion registration;
- **motion estimation and gating**;
- **motion-compensated averaging** of repeated frames;
- potentially **4-D model-based reconstruction** if a reliable deformation field is available.

They are not a free super-resolution mechanism. Non-rigid deformation can mix spatial frequencies, but exploiting that requires a motion-resolved forward model and estimate; unknown natural breathing/heart motion is more likely to add artifacts than to beat the diffraction limit.

### Standing waves

- **Static standing waves** from the ring, housing, room or cable harness do not move with the torso. Averaging over torso motion will not remove them. Use empty-reference subtraction, calibration and frequency/aperture diversity.
- **Body-related multiple-scattering/standing-wave patterns** do change with torso motion | a 5 mm displacement gives only ~0.5 rad of phase shift, less than a quarter of a full 2π cycle. Small motion therefore gives only partial decorrelation. Full decorrelation would need displacements on the order of `lambda/4` (~31 mm), far larger than quiet breathing.
- Averaging frames with different motion phases would blur moving anatomy. A safer way to suppress standing-wave/speckle artifacts is frequency diversity (20/40 MHz, multiple tones/channels), full-matrix spatial diversity, or motion-resolved reconstruction with gating.
- Our Born model does not contain multiple scattering or true standing waves, so it cannot demonstrate their removal. That requires a high-contrast full-wave or an explicit multipath/clutter model, and is a later test.

## 5. Recommended next Born-only test

Before building a motion-capable scanner or using EM:

1. Simulate a 48-node layer with a sequence of small rigid shifts (0.5, 1, 2, 5 mm) and a sinusoidal respiratory/ cardiac motion phase.
2. Assign each TX slot its own motion state, i.e. model **intra-frame rolling-shutter motion**, not only frame-to-frame jumps.
3. Compare: single frame, motion-averaged, motion-corrected/registered averaging, and motion-gated reconstruction.
4. Measure whether any metric improves beyond noise averaging and confirm the PSF remains ~32 mm.
5. Only in a full-wave/high-contrast model, add a static clutter/multipath channel and test whether motion averaging removes any part of it. Static clutter should be removed by calibration, not motion.

Until that is done, the practical conclusion is:

- **Best-case frame rate:** ~2–10 Hz for a 48-node one-channel layer, ~0.5–2.6 Hz for 4 × HT20; ~0.1–0.45 Hz for 1,104 nodes at one channel, ~0.02–0.11 Hz for 1,104 nodes over 4 × HT20.
- **Global shutter:** only per TX packet, not full matrix.
- **Motion:** use it for gating/estimation/denoising; do not expect it to beat the 32 mm PSF or remove static standing waves.
