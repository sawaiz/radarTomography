# A23 — Design review, 29 December 2026

Two independent reviews of the repository at `c1bbb16`. They do not change the A20 hardware selection. The labels A21 (C5 plus C3) and A22 (diode converter) stay deferred. No board should be ordered from this note.

| Review | Scope |
|---|---|
| [Grok](#grok) | Feasibility of the imaging claims, and the hardware changes that follow from the measurements already in the repo |
| [Gemini](#gemini) | Progress since A19, the C3 bench path, the local FDTD solver check, and the host TX→RX→TX timing model |

## Shared conclusion

The 16-node A20 desktop is a feasible bench instrument for a strong scatterer in air. It is not yet an interior imager. The 64 × 32 full-body array is a planning figure, not the next build.

The gate is a measured complex residual: two receivers, one source, a same-burst monitor, fixed gain, then a retune, a reset, and a temperature change. A shared clock reduces drift. It does not set the RF carrier phase. Extra nodes, extra rows, simultaneous transmission, and chirps did not recover bone pairs or torso interiors in the synthetic studies.

## Grok

### Feasibility by claim

| Claim | Verdict | Basis already in the repo |
|---|---|---|
| Two or three C5s, one channel, frozen gain, cabled or short air path | Feasible as the next experiment | ESPARGOS shows calibrated CSI arrays. This hardware still has to show TX→RX→TX phase after retune, reset, and temperature change. |
| 16-node ring, one 2.4 GHz channel, strong object in air | Feasible after that gate | Direct paths are strong. Empty-scene subtraction can localize a large phase disturbance if the receiver stays linear. |
| Quantitative permittivity of a low-loss phantom | Later | Needs a measured element pattern, a receiver-referred link budget, and a forward model that includes multiple scattering. |
| Torso or forearm interior, bone pairs | Not supported | 16 × 8 and 32 × 8 recover outline (whole-cylinder r ≈ 0.73–0.85) and miss the interior (r ≈ 0.23–0.42). The bone control matched zero reliable pairs. More nodes, rows, multi-TX, and chirps did not fix it. See [A19](A19-working-a16-and-fullbody.md). |
| 5.8 GHz interior | Not supported | 12 of 7,790 long torso chords cleared 3× synthetic noise. Interior r was −0.09. The isolated patch peaks 48° off the bore axis and is −10.5 dB on axis. |
| Sub-GHz diode translation of a Wi-Fi packet | Poor first experiment | A 60 mm tile is about 0.05λ at 256 MHz. Conversion loss, native 2.4 GHz leakage, and image rejection dominate. |
| 64 × 32, 2,048 nodes | Planning only | 1.61 GB per 12-tone array. Optimistic slot time is minutes. Extrapolated low-band FDTD is on the order of weeks. A larger ring did not improve interior recovery. |

Eighty megahertz of Wi-Fi bandwidth is a two-way cell of about 1.9 m, larger than the ring. The measurement is interferometry around the object. The useful product is a change in a complex multistatic matrix.

### Design changes

1. **Write the dynamic-range budget before the next layout.** A +20 dBm tone across the 0.36 m bore is about 31 dB of free-space loss at 2.44 GHz, so the direct path can arrive near 0 dBm. The 16 × 8 model puts scatter 30–41 dB below the direct path. A Wi-Fi AGC set on the direct path compresses or buries that scatter. Empty-minus-loaded subtraction requires both captures to be linear and to share a gain code. The first board needs a conducted attenuator, a fixed-gain mode, and a clip flag. A power sweep on two nodes sets the transmit level.

2. **Take 5.8 GHz out of the first imaging claim.** The isolated-tile pattern peaks 48° off the inward axis. High-band scores that use this pattern inherit it. If the patch stays on the board, redesign it for a bore-sight lobe with the ring, the ground aperture, and the feed present.

3. **Hold the second 2.4 GHz ring.** One suspended ring is a credible n=1 radiator: openEMS parallel resonance 2.461 GHz, Q ≈ 32, about 50 MHz at −10 dB after a match. That is one Wi-Fi channel. The second ring is an ideal coupled-resonator estimate (8.1 mm, −10.4 dB). The CAD copper-to-copper gap is about 8.94 mm, and there is no full-wave S11 of the pair. One channel and one ring are enough for the coherence experiment.

4. **Make the monitor a part, not a reserved sentence.** [A15](A15-sequential-calibration.md) requires an H/V/CAL path and a same-burst transmit monitor. A20 has two BGS12WN6 SPDTs and no CAL throw. A CAL throw that disconnects the scene receiver cannot timestamp the burst the scene just heard. Use a directional coupler into one always-receiving reference node, or a cabled tap on the first fixture.

5. **Solve one band, then two tiles.** The ring model has no patch. The pattern model has no switches, vias, housing, or neighbours. Pitch is 64.4 mm, about λ/2 at 2.44 GHz, so adjacent tiles will couple. The next electromagnetic object is one band, one feed, the real switch, and a short launch, then two tiles at 64.4 mm.

6. **Stop buying resolution with node count.** 16 × 8 to 32 × 8 moved the free-space two-point split from 57 mm to 55 mm at 2.44 GHz and did not raise interior correlation. Simultaneous multi-TX stayed near interior r ≈ 0.43, the same neighbourhood as a repeated sequential scan.

### Build order

1. Two C5s plus one observer. Fixed gain, one channel, a terminated line, then a known delay. Record phase and amplitude across retune, reset, and temperature. That residual sets the reconstruction tolerance.
2. One 2.4 GHz radiator with a U.FL bypass. Schematic, ERC, and a clean DRC before any order. Pi-match placeholders, switch, and coupler tap. Leave the 5.8 GHz patch off or unconnected. Skip the second ring until the coupled S11 exists.
3. Power sweep into a receiver. The conducted level where the direct path stops compressing becomes the array transmit setting.
4. Sixteen nodes after steps 1–3. First target: a dielectric cylinder in air, held-out positions, empty reference, one polarization, one channel.
5. One differential full-wave case: empty versus a small cylinder, a few transmitters, noise in dBm at the receiver. Keep the Born solver as a regression. A 30 mm lung change comes after the air cylinder is stable.

The exterior-field fit remains a valid air-side check: 12.7–16.4% complex error on held-out receivers, against 27.7–39.0% for the direct field, with the tissue interior left blank. The native low-band column (relative complex change 0.307, about 9 dB of opposite-side shadow) is one ideal transmitter, not an A20 tile sweep.

## Gemini

Reviewed locally on 29 December 2026 in Antigravity (Gemini Helium). The sandbox was offline, so Chimera progress is the committed snapshot, not a live queue. The C3 firmware, USB pull, render, and host timing model landed in `c1bbb16`. ESP-IDF and esptool were not installed on the host, so no board was flashed and no physical capture was taken.

### Priority list from the progress pass

1. Finish the Chimera 32 × 8 queue and test whether the 30 mm lung-insert change (committed median about −62 dB relative to torso scatter, 24/128 triplets at the 10:23 snapshot) survives receiver noise, drift, and blank repeats.
2. Converge the two-carrier tile to −40 dB and include the feed, the match, and the PETG dielectric. The 2.44 GHz run stopped near −35 dB. The CAD ring spacing is about 8.94 mm, not the ideal 8.1 mm.
3. Repair the A20 PCB before treating it as a netlist. Both 5.8 GHz feed vias in [SAWAIZ-C5-60-HR8.kicad_pcb](../../cad/SAWAIZ-C5-60-HR8.kicad_pcb) at (151.5, 105) and (148.5, 102) are net `RF_5G_H`. The generator writes `RF_5G_V` on the second via. There is still no schematic or ERC. QFN48 pins 25–31 still need a datasheet check. The six M2 keepouts are missing. The CAL path and the same-burst monitor are undesigned.
4. Reprice the populated A20 board. Older cost and power notes still include the deleted magnetometer, H-bridge, and coils.
5. Leave A21 and A22 off the tile until a shielded two-node fixture beats its own leakage floor.

### Local FDTD check

Fixed 900-step comparison, about 3.0 million cells, 255 probes, 2.437 GHz, Apple M3. Numbers are in [solver_check/summary.json](../../results/tomography/solver_check/summary.json).

| Scene | openEMS | Rust `ems` 0.0.18 | LightSim 0.1.3 Metal |
|---|---:|---:|---:|
| empty | 20.83 s | 9.33 s (2.23×) | 9.05 s (2.30×) |
| torso | 58.70 s | 10.99 s (5.34×) | 11.18 s (5.25×) |
| insert | 67.88 s | 10.59 s (6.41×) | 11.66 s (5.82×) |

Rust `ems` matches openEMS total field to about 0.2% after a scalar calibration, and the torso-minus-empty scatter to 0.41%. On this single-transmitter case the insert-minus-torso change is about −91 dB. `ems` tracks that difference within 1.3 dB (21.7% relative). LightSim’s 9.4–9.7% total-field mismatch swamps it (138% on the insert difference). Use `ems` for fast torso and insert sweeps. Use LightSim for qualitative previews only.

### C3 bench and picosecond timing

Host tests only. The SNR fix in `sawaiz_iq_align.c` removed the sinc roll-off bias: across 12 trials, `snr_db` moved from a 6.46–14.48 dB spread to 16.03–16.06 dB. Clock-estimate error stayed at 0.00162 ppm maximum. `checks_c3_iq_align.py` passed.

[pull_c3_bench.py](../../firmware/c3_iq_align/pull_c3_bench.py) and [render_c3_captures.py](../../firmware/c3_iq_align/render_c3_captures.py) are the three-board USB path. The synthetic preview is in [results/c3_bench/demo_preview](../../results/c3_bench/demo_preview/report.json). It is simulated data, not a capture from the boards. When the boards arrive: install ESP-IDF, apply the patch at ESP-SDR `18edfec`, flash, then pull with manual gain and an attenuated common CW pilot. Watch `clipped_samples`. This firmware build does not transmit.

The TX→RX→TX timing model is [results/c3_txrx_ps_timing/summary.json](../../results/c3_txrx_ps_timing/summary.json), using the compiled C estimator. One degree at 2.41325 GHz is 1.15 ps. A preserved carrier is coherent in the model (circular standard deviation 0.65°, about 0.74 ps). A 180° or 90° discrete ambiguity and a random residual are not. The carrier-phase Cramér–Rao bound at 20 dB is 0.036 ps and is wrap-ambiguous modulo 414 ps. The absolute epoch bound at 20 dB is 69 ps for a 4.4 MHz capture, 15 ps for 20 MHz, and 7.6 ps for 40 MHz. A shared trigger or a wideband waveform is still required for a cross-device epoch. The three-board roles in the model are A = TX→RX→TX, B = continuous observer, C = common reference.

## What to do next

Run the two-node phase fixture and the conducted power sweep before any 16-up PCB. Repair the `RF_5G_V` via when the schematic is drawn. Use Rust `ems` for the next differential forward checks. Flash the three C3 boards only as a phase instrument, with fixed gain and a cabled pilot, and treat the picosecond figures above as a host model until a capture exists.
