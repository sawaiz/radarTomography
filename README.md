# Microwave Tomography

The current [A20 RF-only design](docs/hex64/A20-rf-only.md) uses ESP32-C5HR8 radios, two switched H/V feeds per band, a 13 mm 5.8 GHz patch and a driven/passive pair of 2.4 GHz rings. The 16-node desktop has a 362.844 mm module-centre diameter. The optional sub-GHz converter is a bench proposal only.

The [A16](docs/hex64/A16-ideal-c5-unit.md) single-carrier and [A19](docs/hex64/A19-working-a16-and-fullbody.md) two-carrier studies remain historical references. A20 retains the A19 housing and RF geometry. Earlier sensor counts, electronics budgets and winding studies do not describe the current hardware.


## Web console and ESP-SDR receiver

[Desktop viewer](apps/c3_desktop/index.html) · [Large controls](apps/c3_vision/index.html) · [Setup, capture formats and calibration](docs/console/README.md)

Run `.venv/bin/python firmware/c3_iq_align/live_dashboard.py` and open [C3 receiver](http://127.0.0.1:8765/#rx) for single bursts, repeat capture and a scrolling waterfall. Use compatible [ESP-SDR](https://github.com/ESPARGOS/esp-sdr) receive firmware or open a saved IQ file. Each 16,380-sample burst is continuous internally. USB transfers leave gaps.

The [ESPARGOS](https://espargos.net/)-inspired array tools start with simulated signals. Import calibrated CSI or a radar cube for replay. The 3D viewer opens saved reconstructions. Live C3 IQ alone does not provide a coherent array or a measured 3D image.

[![Microwave Tomography simulated spatial spectrum](docs/console/music.png)](docs/console/README.md)

## Three C3s on Chimera

**Start at gain 44 and 40 MS/s for phase measurements.** For a longer capture, use 16 MS/s. Three USB-only ESP32-C3 Super Minis took turns sending standard ESP-NOW packets at 2.412 GHz while the other two captured raw IQ. This test used the stock Wi-Fi transmitter. Arbitrary IQ replay is a separate bench mode.

Each run had ten rounds, or 30 turns. A turn passed when both receivers produced usable training fits and matching payloads. All 300 receiver files passed CRC verification. The phase columns show median absolute prediction error on the final 12 µs of the analyzed payload. Both methods used the same accepted turns.

| Run | Gain | MS/s | Window (µs) | Paired turns | Fixed phase → drift correction | Suppression after correction |
|---|---:|---:|---:|---:|---:|---:|
| Previous | 40 | 40 | 409.50 | 25/30 | 4.20° → 1.49° | 10.65 dB |
| Previous | 48 | 40 | 409.50 | 23/30 | 2.20° → 0.81° | 16.50 dB |
| New | 44 | 40 | 409.50 | 26/30 | 3.00° → 0.99° | 12.08 dB |
| Long window | 44 | 16 | 1,023.75 | 28/30 | 4.51° → 1.45° | 7.84 dB |
| Independent live check | 44 | 40 | 409.50 | 22/30 | 1.51° → 0.66° | 12.60 dB |

Gain 48 gave the strongest suppression but clipped once. The longer window caught the most pairs in this small comparison. Lowering the sample rate also changes bandwidth and interpolation accuracy. The repeat at 40 MS/s shows how much the success rate can vary. **The phase improvement applies within one packet.** Independent oscillators and resets still prevent coherent averaging across turns or interpreting these angles as displacement.

[Setup and replay](docs/console/reference.md) · [Measured summary and rejection counts](docs/console/c3-phase.json) · [Simulated example for Sessions](docs/console/reference-example.json)

### Fixed roles and two pilots per capture

**Use two closely spaced ESP-NOW packets in one IQ capture for short-term relative phase.** Keeping the same transmitter and receivers powered between captures did not give reliable phase prediction across 350 ms gaps.

All three boards ran the new firmware at gain 44 and 16 MS/s. Each series held one TX and two RX roles for 16 captures without a restart, with all three TX choices tested in separate series. The first pilot supplied the phase and drift estimate. The second supplied the comparison. Each row pools 48 scheduled captures. Errors are absolute wrapped differences between predicted and observed receiver-pair phase, scored on accepted captures only.

| Series | Accepted | Median pilot spacing | Earlier short fit | 80 µs fit | 80 µs fit, 90th percentile |
|---|---:|---:|---:|---:|---:|
| Back-to-back requests | 42/48 | 235 µs | 16.0° | 2.0° | 5.2° |
| Independent repeat | 39/48 | 235 µs | 14.6° | 1.9° | 6.6° |
| 200 µs extra request delay | 14/48 | 496 µs | 49.2° | 3.1° | 10.2° |

As a negative control, substituting the next accepted second-pilot phase from the same series raised median errors to 86.7° and 84.2° in the two short-gap runs. All 288 receiver files passed CRC verification. Longer spacing frequently lost the second training field from the 1,024 µs window. The previous single-packet result of 1.45° at this gain and rate tested a much shorter prediction inside one packet. The short-fit column above extends that earlier method to the second packet for a direct comparison.

Across adjacent 350 ms captures, extrapolating from the previous first pilot gave median errors of **89.8° and 84.6°** in the two short-gap runs. The older reset-between-turns run had 91.2° median uncorrected change for adjacent visits to the same sender, at a different cadence. These comparisons do not isolate the effect of resets. There was no calibrated RF reference or known physical motion. The measurements do not establish absolute phase accuracy, displacement sensitivity or coherent imaging across turns.

[Fixed-role procedure and analysis](firmware/c3_iq_align/ROTATION.md#fixed-role-pilot-pairs) · [Per-sender results and rejection counts](docs/console/c3-pairs.json)

## Chirp Lab and C3 timing

[Open Chirp Lab locally](http://127.0.0.1:8765/#chirp) · [All five waveforms, previous results and C3 replay evidence](docs/console/chirp.md)

### Chirps with measured C3 noise and clock offsets

**The separate reference path made the biggest difference.** Chirp Lab now compares simulated 80 µs waveforms using real gain-44 Wi-Fi capture backgrounds. Select **Chimera · motion study** in the Chirp Lab page to change the echo strength, displacement and detection threshold. The model uses 16 MS/s, 10 MHz sweeps and the measured pilot spacing, typically 235 µs. It assumes the burst start is known.

| Method | Stationary median phase error | False alarms, isolated | Isolated step at ≥90% detection | 10 mm detection, echo at 25% of direct field |
|---|---:|---:|---:|---:|
| Recorded Wi-Fi residual + simulated motion | 1.93° | 2.6% | 3 mm | 42.9% |
| Up / down | 3.36° | 0% | 5 mm | 23.1% |
| Coded quartet | 3.47° | 2.6% | 5 mm | 29.5% |
| Independent pilot–chirp–pilot | 0.82° | 2.6% | 1 mm | 88.5% |
| Four continuous up/down pairs | 3.48° | 0% | 5 mm | 27.9% |
| Pilots through the moving path | 0.82° | 2.6% | Not reached | 2.2% |

The threshold was three times the stationary RMS error on 42 calibration records. The table scores 39 separate repeat records. **Displacements were simulated.** Shared-path pilots can cancel motion along with drift. No method reached 90% detection by 10 mm with a 25% echo under this threshold. The independent bracket requires a stable reference bypassing the moving path. The current three chip antennas have no such dedicated path.

[Method and assumptions](docs/console/chirp.md#chimera-motion-study) · [Simulation data](docs/console/chirp-motion.json) · [Receiver correlation checks](docs/console/usb-chirp.json)

**Shielded hardware check.** Both C3 receivers detected uploaded ±1.25 MHz tones and an 80 µs up/down chirp at 2.437 GHz using only USB for scheduling. The first attempt recorded too early. Starting RX three USB frames later raised chirp correlation to **0.840 and 0.844** against 0.107 and 0.099 with TX disabled. This verifies 40 MS/s IQ playback on this bench. Absolute RF power remains unmeasured. [Timing, captures and limitations](firmware/c3_iq_align/IQTX.md#usb-frame-experiment)

![Two C3 receivers following uploaded tones and an up/down chirp](docs/console/usb-aligned.png)

### Three C3s · measured phase repeatability

**80 MS/s TX gave the lowest short-term error.** Two receivers at 16 MS/s recorded two 40 µs sweeps per shot. All 32 shots passed. At 80 MS/s, fitting a fixed pair bias on eight shots reduced median absolute error on the other eight from 2.59° to 0.63°. At 40 MS/s it fell from 2.32° to 1.51°. Earlier Wi-Fi pilots reached 1.9° over 235 µs with a different fit and spacing. Across separate chirp shots the median phase changes were 74° and 97° at 40 and 80 MS/s respectively.

With **simulated** motion added to calibrated errors, the smallest tested isolated steps reaching 90% detection were 3 mm and 1 mm respectively. A 25% echo reached only 34% and 81% detection at 10 mm. No moving target was measured. [Calibration, limits and 2–100 node positioning estimates](firmware/c3_iq_align/IQTX.md#paired-pilot-measurements) · [Per-shot data](docs/console/usb-phase.json)

### USB-only reference tracking · 80 MS/s on all three C3s

**The reference improved short-term prediction. Phase lock was lost between captures.** A fixed third board monitored the same chirp as the sensing receiver. Over 15 test bursts the calibrated median 40 µs error fell from 1.68° with sensing alone to 1.01° with the reference. The earlier 80 MS/s TX and 16 MS/s RX run reached 0.63°. Keep that combination as the baseline for this waveform.

The new tracker follows phase in 5 µs blocks within each burst. Across 3.57 s median gaps, extrapolating the previous clock offset still gave 82° median error. With three boards there is only one differential projection. An idealized ten-board ring projects to 0.256 mm local XY RMS, up from 0.150 mm previously. Absolute positioning remains unverified. [Setup, limits and 2–100 board comparison](firmware/c3_iq_align/IQTX.md#usb-only-reference-tracking-at-80-mss) · [Results and phase traces](docs/console/usb-track.json)

### On-device phase and same-antenna reference · 80 TX / 16 RX

**Compact phase reports cut median USB readout from 109 ms to 6.3 ms.** The three C3s completed 24 raw and six compact shots. The +6 MHz pilot ran throughout each 80 µs pair of chirps. Between shots it was off. The prior clock estimate missed the next carrier phase by a median 85°, so phase still needs to be reacquired.

Fractional timing correction reduced the median change in the chirp-to-pilot ratio from 46.64° to 1.68°. It also removes real propagation delay. Use this for channel-change tests. For displacement, the calibrated 40 µs prediction error was 0.76° versus 0.63° in the earlier 80 TX / 16 RX run. The corresponding ideal ten-board XY estimate was 0.211 mm versus 0.150 mm. Neither is measured positioning accuracy.

[Bench comparison, limitations and frequency-domain method](firmware/c3_iq_align/IQTX.md#same-receiver-pilot-and-frequency-domain-tracking) · [Phase plot](docs/console/usb-pilot.png) · [Measurements](docs/console/usb-pilot.json)

### Cached waveforms and scheduled capture on Chimera

**Four shots per upload raised throughput from 0.277 to 0.842 captures/s.** Three USB-only C3s scheduled their own shots at 1.05 s intervals, with 80 MS/s TX and 16 MS/s RX. Both receivers saved phase reports and short IQ windows before USB readout. Of 32 shots, 31 passed validation.

The timing-corrected channel ratio changed by a median 1.25° between shots, previously 1.68°. Carrier prediction still missed by 91°. The calibrated within-burst error increased from 0.76° to 1.39° median. The ideal ten-board local XY estimate rose from 0.211 to 0.263 mm RMS. Absolute positioning remains unverified. [Batch measurements, limitations and the C6 SDR comparison](firmware/c3_iq_align/IQTX.md#cached-four-shot-batches) · [Per-shot data](docs/console/usb-batch.json)

### On-device C3 pilot tracking · 80 MS/s TX and 16 MS/s RX

**Both receivers detected all 32 scheduled chirps with no extra locks.** The USB-only test kept RX running for 3.15 seconds per four-shot batch. Each board checked the pilot every 840 µs and reported phase every 4 µs inside each detection.

The capture rate stayed at 0.854 shots/s. With saved IQ, median 40 µs phase prediction error was 0.83°, compared with 1.21° for the previous dual-bank run and 0.73° for the single-half control. Phase reports alone gave 3.72°. Keep the IQ excerpts for precision work. Across the silent gaps, full-IQ prediction still missed by 87.75°. Three boards could not establish absolute XY accuracy.

[Bench comparison and reproduction](firmware/c3_iq_align/IQTX.md#continuous-on-device-pilot-tracking) · [Measured phase tracks and receiver counters](docs/console/usb-continuous-pilot.json)

### Continuous C3 reception on two physical SRAM blocks

**Both USB receivers kept sampling for 1.2 seconds at 16 MS/s.** Each switched blocks 1,172 times per trial while the CPU read the released block. All six receive-only trials passed. The firmware checks a subset of the stream locally. It does not stream full IQ over USB or track a carrier through silence.

In a separate 80 MS/s TX test, all 32 paired shots passed. The receive window grew from 1.025 to 4.061 ms. Throughput stayed at 0.854 shots/s. Median within-burst phase error rose from 0.73° in the single-half control to 1.21°. Across shots the carrier prediction still missed by 75.67°. Three boards provided one differential path, insufficient for an absolute XY fix. Keep the single-half mode for routine captures.

[Bench comparison and build](firmware/c3_iq_align/IQTX.md#minimal-dual-bank-c3-receiver) · [Phase measurements](docs/console/usb-dual.json) · [Endurance checks](docs/console/usb-dual-probe.json)

### Alternating C3 SRAM halves · 80 TX / 16 RX

**SRAM switching worked within a capture. Both halves shared one ownership block in this earlier build.** Both receivers alternated halves 31 times per acquisition. The 6 MHz pilot showed no one-sample phase slip at 79 testable boundaries. The CPU read 0 of 96 known markers in the inactive half while capture was running and all 96 after it stopped. Both halves share the same ownership block.

Keep single-half capture as the default. Alternating delivered 0.854 shots/s versus 0.855 in the matched control. Carrier prediction still missed by 89° across shots. The idealized ten-board local XY estimate was 0.196 mm RMS versus 0.189 mm in the control. No absolute positioning was measured. [Bench results and memory limits](firmware/c3_iq_align/IQTX.md#alternating-sram-halves-on-the-c3) · [Phase tracks](docs/console/usb-banks.json) · [CPU visibility checks](docs/console/usb-bank-probe.json)

### Earlier waveform benchmarks

[Two-board IQ replay and verification](firmware/c3_iq_align/IQTX.md) uses **c3-rx** on the first C3 and the dedicated **c3-iq-tx** on the second in a shielded fixture. The DAC reported completion at 40 and 80 MS/s. The first paired USB attempt did not confirm RF output. The host now waits for receiver arming and can trigger capture over GPIO4. Stock ESP-NOW rotation remains the starting point for wireless packet measurements.

At 40 MS/s with one simulated echo, differential timing and phase RMSE were **2.75 ns and 3.04°** for the 20 MHz coded quartet, **3.79 ns and 3.78°** for the new Wi-Fi control and **4.15 ns and 4.10°** in the earlier full-packet test. The new short-buffer trials omit trigger-window failures and use different noise assumptions. The comparison measures waveform fitting.

**80 MS/s simulation.** The [40 MHz sweep](docs/console/lab-40.json) gave the lowest echo-case error with the coded quartet at **0.723 ns and 1.40°**. At the same rate the 20 MHz quartet gave 2.77 ns and 3.07°. Confirm the actual analog passband and capture success rate before relying on the wider sweep. Chirp Lab defaults to 80 MS/s for simulation. The hardware receiver retains its own settings.

**Displacement sensitivity** describes the motion distinguishable from measured phase fluctuations. At 2.44 GHz, 1 mm of path change in air produces about 2.93° of phase change. The lab converts phase noise to motion for two simple geometries. Tomographic resolution requires a separate spatial test.

[![Chirp Lab simulation](docs/console/chirp.png)](docs/console/chirp.md)

## Two-band change detection and four-board preparation

[Inspect the 3D change maps](results/tomography/replay/change.html) and [noise and drift results](results/tomography/replay/README.md). With 60 dB effective SNR and 0.1° phase error per endpoint, the lower band triggered on 31 of 128 changes and 12 of 128 unchanged scans. The high-band median miss was 160 mm among 10 triggered examples in a separate three-tone analysis of the first 32 changes. The ideal high-band baseline missed by 30 mm. These simulations are sensitivity tests.

The [four Super Mini setup](firmware/c3_iq_align/SUPERMINI.md) uses the photographed red C3 ceramic antenna and stock USB boards. One board transmits while three record the same packet. The host rotates through all 12 directed links. Start at 2412 MHz and 40 MS/s. Measure drift and relative angular response before interpreting a change. The 915 MHz sweep requires separate RF hardware.

## Vector and lower-band torso reconstruction

**The 915 MHz sweep gave a stronger relative change signal, but 2.4 GHz localized it more accurately.** Chimera completed 96 Rust ems simulations across 32 transmit positions and eight layers. A final [openEMS check at one site](results/tomography/night1230/vector/check.json) agreed within 0.32 dB on the relative change signal. The comparison reuses the existing 2.4 GHz openEMS recordings. [Open the offline 3D comparison](results/tomography/night1230/vector/compare.html) or read the [methods, validation and limitations](results/tomography/night1230/vector/README.md).

| Reconstruction | Interior conductivity correlation | 30 mm change peak error |
|---|---:|---:|
| 2.4 GHz full-window HH | 0.120 | 30.1 mm |
| 2.4 GHz scalar nonlinear | 0.184 | — |
| 2.4 GHz vector, H and V receive | 0.174 | 30.1 mm |
| 915 MHz sweep | −0.048 | 63.6 mm |
| Both bands | 0.173 | 51.6 mm |

The density fit and differential localization are separate experiments. The two-band density fit uses a lower-band prior. The two-band localization combines normalized change images. Every peak fell outside the 15 mm radius of the simulated inclusion. Keep 2.4 GHz as the localization baseline. The lower band merits further testing for change detection with a realistic noise floor. These idealized field probes do not establish performance of an ESP radio or the PCB antenna.

![Central density slices and locations of differential peaks](results/tomography/night1230/vector/compare.png)

## Chimera results · 30 December 2026

Both jobs finished successfully. [View the 3D comparison offline](results/tomography/night1230/density.html) by downloading the HTML and opening it in a browser. The [full report](results/tomography/night1230/README.md) includes the field images, arrays and final CSV tables.

- **32 × 8 torso ring** — All 96 openEMS cases completed. Matching 32 H transmitters across both runs, the longer window moved the insert peak from 35.0 to 30.1 mm off target. The two attenuation volumes correlate at 0.979. The extended map predicted unseen links less accurately, and neither map resolved the insert reliably.
- **Three C3 boards** — All 396 batches completed, totaling 76,032 simulated receiver pairs. The 16 and 40 MS/s tests passed every pair. At 80 MS/s, 75% passed. The optional [later capture mode](firmware/c3_iq_align/ROTATION.md#late-capture-at-80-mss) raised that to 83.7% in a channel 6 replay with variable packet delays. Start with 40 MS/s for the physical test.

![Matched torso attenuation maps and their signed difference](results/tomography/night1230/density.png)

## First test with three ESP32-C3 boards

Use the same **c3-rotate** firmware on all three stock USB-C boards. Each has one fixed chip antenna. The [rotation guide](firmware/c3_iq_align/ROTATION.md) covers building, flashing and collecting six directed links per round. A transmits while B and C capture raw IQ, then B and C take their turns. No switch, external access point or trigger wire is required by this design.

The host estimates local packet timing, frequency offset, phase and amplitude directly from IQ. The boards restart between roles. Independent clocks and oscillator phases prevent interpreting the measured lag as distance or combining phases across turns without calibration. For USB diagnostics only, use the separate [receive-only image and three-board check](firmware/c3_iq_align/TIMING.md#first-day-with-three-c3s).

**Start the rate comparison at 40 MS/s** with the stock 160 MHz CPU. The same image supports all three rates. Use `--rate-msps 40` in [rotate_c3.py](firmware/c3_iq_align/rotate_c3.py). Omitting it keeps the original 16 MS/s behavior.

| IQ rate | RX lead | Buffer duration | Direct timing / phase RMSE | One echo, timing / phase RMSE | Both windows fit under variable delay |
|---|---:|---:|---:|---:|---:|
| 16 MS/s | 400 µs | 1,023.75 µs | 4.32 ns / 1.29° | 5.96 ns / 4.30° | 100% |
| 40 MS/s | 120 µs | 409.50 µs | 1.67 ns / 0.99° | 4.15 ns / 4.10° | 100% |
| 80 MS/s | 32 µs | 204.75 µs | 0.93 ns / 0.96° | 3.91 ns / 4.11° | 73.84% |

These are **simulated receiver-pair errors** with independent ±10 ppm sampling offsets. The final column is a separate timing-window stress test. The shorter lead at 80 MS/s reduces accumulated clock error, but also leaves less room for delayed packets. See the [simulation assumptions and three-rate test](firmware/c3_iq_align/ROTATION.md#sample-rate-comparison) before interpreting these numbers as hardware performance.

**Verification on 30 December 2026.** Chimera built the C3 rotation, C3 receiver, C3 shielded fixture source and C5 receiver images. All four passed checksum checks. The simulated rotation passed at all three rates, along with 228 linked-code emulator cases. See the three-board measurements above for subsequent hardware results. A20 remains C5-only.

## Eight-level reconstruction

[Explore the 32 × 8 simulation and fixed-antenna comparisons](results/tomography/overnight/README.md). Including paths between levels reduced prediction error by 28% in the dual-polarization model. The reconstruction shows broad attenuation structure, with weak agreement inside the phantom. A single fixed antenna per node is a separate simulation case. Three physical boards will test repeatability and contrast.

![Three orthogonal slices of the eight-level inversion](results/tomography/overnight/density.png)

## Direct IQ timing and Chimera tests

Start with the [triggered receiver and calibration guide](firmware/c3_iq_align/TIMING.md). It covers the C3 receive and fixture builds, experimental C5 IQALIGN port, direct waveform timing, three-burst drift correction and a separate TUM packet comparison. Physical validation is pending.

The [Chimera solver comparison](results/tomography/solver_check/README.md) favors Rust ems for the next exploratory runs. Use matched time windows before subtracting field responses. Earlier adaptive-duration insert estimates can be dominated by different waveform lengths.

## Current build decision · one ESP32-C5 per node

Keep **A20 C5-only** for the first ring. Each slot has one transmitter and the other nodes can listen concurrently. Switch bands and polarizations sequentially. Use a reserved C5 receiver for the proposed same-burst reference and retain the clock and sync interface. Reference routing and phase repeatability are still open. The first bench check uses two C5s on a known path, then adds the reference receiver to test phase after retuning.

| Option | Status | Question it would answer |
|---|---|---|
| A20 · one C5 | Current hardware | How much can calibrated multistatic Wi-Fi measurements recover? |
| A21 · C5 plus C3 | Deferred concept | Can a second radio recover the local 2.4 GHz return while the first one transmits? |
| A22 · C5 plus a diode converter and pump | Deferred concept | Can frequency translation add useful lower-band measurements at acceptable loss? |

A21 and A22 are labels for discussion only. The current PCB has no C3, Pico, pump or converter. See [converter tradeoffs](#could-an-esp-and-two-diodes-add-a-lower-band) and [dual-radio roles](#could-a-c3-replace-the-extra-c5-or-provide-simultaneous-reception).

## Latest experiments · 29 December 2026

[Four openEMS field and detector views](results/tomography/phase_ring/README.md#four-views-at-2437-ghz) · [Chimera 2.4 GHz run and analysis commands](results/tomography/phase_ring/README.md) · [A19 JLCPCB and AISLER estimates](docs/manufacturing/A19-cost.md)

The 256 and 512 MHz simulations found broad fields and substantial off-target peaks even with ideal phase conjugation. Correcting drift and motion improved single-change localization in a known 2D slice. The new 32 × 8 openEMS run tests a 30 mm lung change against matched torso and empty references.

[Panel patterns](results/tomography/panel10/) · [Human imaging](results/tomography/panel_human/) · [Wi-Fi layouts](results/tomography/wifi_panel/) · [Unknown depth](results/tomography/blind3d/) · [Cylinder and internal controls](results/tomography/ring32/)

**Acquisition decision.** Use calibrated sequential transmission for the first prototype, with one transmitting node per slot and the other nodes receiving. Retain H/V/CAL switching, common-clock and capture-sync provisions, RF reference distribution and a same-burst TX monitor interface for later simultaneous coherent transmission. The A20 concept retains **two BGS12WN6 SPDT switches**, which have no CAL throw; a separate calibration provision is unresolved. The reference hardware and connector routing remain to be designed.

[Calibration and bring-up plan](docs/hex64/A15-sequential-calibration.md) · [Acquisition design contract](cad/acquisition_design.json). Calibration covers receive-chain offsets, each transmit/feed state, frequency changes and empty/loaded scene alignment. A separate reference receiver must track burst phase while scene receivers capture. Start with two receivers and a controlled source before expanding to sixteen nodes.

## 3D field reconstruction from the receivers

[Download the interactive 3D viewer](results/tomography/phase_ring/reconstruction/viewer.html) · [Model and validation](results/tomography/phase_ring/reconstruction/README.md) · [Complex XYZ field data](results/tomography/phase_ring/reconstruction/volume.npz)

Open the downloaded HTML locally to rotate the array, move the three slices or change phase. At 2.437 GHz the reconstruction uses both complex H/V components at 255 simulated receivers, an empty baseline and an approximate torso envelope. It estimates the field in the surrounding air. The blank center excludes the tissue interior, where this model is invalid.

### Blender cutaways

![Oblique 3D wavefronts around a cutaway thorax and the 255 receivers](results/tomography/phase_ring/reconstruction/cutaway_2_124V.png)

The translucent red and blue surfaces show opposite signs of the reconstructed field at one phase. The yellow ring marks the transmitter. The anatomy comes from the supplied phantom. [All four views and rendering details](results/tomography/phase_ring/reconstruction/README.md#blender-cutaways) · [Editable Blender scene](results/tomography/phase_ring/reconstruction/oblique.blend)

### Validation against the forward simulation

![Three reconstructed exterior fields and the independent openEMS check](results/tomography/phase_ring/reconstruction/comparison.png)

Holding out 51 receivers per transmitter gave **12.7–16.4% complex total-field error**, compared with 27.7–39.0% for the direct source alone. The most visible mismatch is in the deep shadow behind the torso for TX 124 V. The organ outlines in the forward examples below come from the known phantom.

### Four earlier openEMS examples

![Empty and loaded wavefronts with oblique and elevated illumination](results/tomography/phase_ring/wavefronts.png)

The colored dots are Chimera detector readings. The field slices are separate openEMS repeats. Select any card for the full-size view. The top pair isolates the effect of adding the torso at fixed illumination. The lower pair changes source position and polarization.

| Empty cylinder · 128 H | Same source with phantom · 128 H |
|---|---|
| [![Empty cylinder](results/tomography/phase_ring/view_1_128H.png)](results/tomography/phase_ring/view_1_128H.png) | [![Torso with same source](results/tomography/phase_ring/view_2_128H.png)](results/tomography/phase_ring/view_2_128H.png) |
| **Oblique · 124 V** | **Elevated · 216 H** |
| [![Oblique illumination](results/tomography/phase_ring/view_3_124V.png)](results/tomography/phase_ring/view_3_124V.png) | [![Elevated illumination](results/tomography/phase_ring/view_4_216H.png)](results/tomography/phase_ring/view_4_216H.png) |

## Could an ESP and two diodes add a lower band?

**Decision for A20 — keep the native C5 radios and leave the converter off the boards.** The most interesting low-cost experiment uses one extra C5 as a shared local oscillator (LO) and one pair of RF Schottky diodes per measurement node. A single C5 cannot supply the GHz tone and measure Wi-Fi concurrently. The comparison below is a design study. No change to the A20 BOM, antenna copper or calibration interface is assumed.

### What two diodes could do

Use a **subharmonic mixer**. Two matched Schottky diodes connected in opposite directions across the same nodes give a conductance that varies twice per LO cycle. With suitable port filters this mixes the packet with twice the pump frequency. It does not require an accessible second-harmonic output from the oscillator. Keep the **packet** in the small-signal region to preserve OFDM. Squaring the packet itself creates intermodulation and corrupts the subcarriers. See [Analog Devices on antiparallel mixers](https://www.analog.com/media/en/technical-documentation/application-notes/subharmonic_mixers_for_high_capacity_millimeterwave_radios.pdf).

```text
Extra C5 in conducted TX-tone mode → 2.4 GHz filter → buffered splitter tree
                                                        │
                                            same pump at each node
                                                        ↓
C5 5 GHz port ⇄ 5 GHz filter + level control ⇄ antiparallel pair ⇄ low-band filter ⇄ low-band antenna
```

The pair is potentially reusable in both directions with sequential TX and RX. Use a diplexer or equivalent frequency-selective matching network to separate the three ports. TX may require attenuation to keep the diodes linear, and RX may need a bypassable LNA. Routing the converter alongside native 5 GHz H/V would require a new bypass switch or a separate fixture. A20's two SPDTs already select polarization. The deleted windings are not required. A separate loaded or external antenna would need measured efficiency, match and isolation at the translated frequency. A 60 mm tile is only about 0.05 free-space wavelengths across at 256 MHz.

[Espressif documents a single-carrier TX tone](https://docs.espressif.com/projects/esp-test-tools/en/latest/esp32c5/development_stage/rf_test_items/wifi_non_signaling_test.html) and [one RF chain per C5](https://github.com/espressif/esp-csi/issues/242). Verify actual frequency, drive, spectral purity and sustained operation into a terminated shielded fixture. This is a test mode, with no established coherent clock output specification. Independent oscillators at every node would add unknown phase. A shared pump still leaves path delay, doubled pump phase error and the C5 packet phase to calibrate.

### Where the translated signal lands

Use the difference on TX and the sum on RX. For a common 2462 MHz pump, twice the pump is 4924 MHz. Example centers below are arithmetic, subject to firmware, regional channel access and filtering.

| C5 packet center | Center after mixing | Potential use |
|---:|---:|---|
| 5180 MHz | 256 MHz | Revisit the 256 MHz simulation |
| 5320 MHz | 396 MHz | Intermediate penetration test |
| 5500 MHz | 576 MHz | Near the 512 MHz experiment |
| 5580 MHz | 656 MHz | Near the 650 MHz experiment |
| 5825 MHz | 901 MHz | Near the 915 MHz experiment |

**512 MHz is a useful counterexample.** This fixed pump would need a 5436 MHz packet center, outside the usual Wi-Fi channel grid. Do not promise continuous coverage. Translation preserves the packet bandwidth, so even a valid center does not imply the translated spectrum can be radiated. Keep early tests cabled, terminated and shielded. Check local spectrum rules before any radiation. The [C5 datasheet](https://documentation.espressif.com/esp32-c5_datasheet_en.pdf) gives the radio tuning limits.

### How cheap could it be?

Incremental USD material scenarios, using the JLCPCB catalog snapshot of 28 December 2026. A [BAT15-02EL](https://www.infineon.com/part/BAT15-02EL) is a candidate mixer diode, not a validated matched pair. Use two single devices per node. The catalog price is for the purchased quantity across all nodes. No assembly, PCB, spare parts, antenna, cabling, shielding, tax or freight is included.

| Nodes | Diodes ordered | JLC C533619 each | Pair per node | Pair plus $0.30–1.00 passive allowance | Ideal pump split loss |
|---:|---:|---:|---:|---:|---:|
| 16 | 32 | $0.3015 | $0.603 | $0.90–1.60 | 12.0 dB |
| 32 | 64 | $0.2357 | $0.471 | $0.77–1.47 | 15.1 dB |
| 256 | 512 | $0.1723 | $0.345 | $0.64–1.34 | 24.1 dB |

Budget **$2–5 per node** for a first single-band local circuit if the filter, level control and switching can be simple. This is an engineering allowance, not a quote or a complete receiver. A 16-node illustration with $40–100 reserved for one shared source, buffers and distribution adds $2.50–6.25 per node, giving **$4.50–11.25 per node** before the exclusions above. Do not extrapolate the shared allowance to 256 nodes.

The distribution budget depends on measured conversion loss versus pump power. Ideal splitting costs 10 log10(N) dB. If a pair needs +7 dBm, even a lossless 16-way split requires +19 dBm from the source and 256 ways require +31 dBm. This is an example, not a diode drive specification. Cable, filter and splitter losses increase the requirement. Try distributing only to the active TX and one selected RX first. That saves drive at the cost of parallel reception. Two conversions also consume link margin. A measured 10 dB loss per conversion would cost 20 dB per link before antenna and propagation losses.

### Other approaches considered

| Approach | What it buys | What limits it |
|---|---|---|
| Same ESP GPIO clock and passive filter | No extra RF source | [C5 LEDC](https://docs.espressif.com/projects/esp-idf/en/stable/esp32c5/api-reference/peripherals/ledc.html) reaches 40 MHz at one-bit duty. A 49th harmonic at 1960 MHz could mix 2437 MHz to 477 MHz in a fundamental mixer. Even an ideal square wave puts that harmonic 33.8 dB below the fundamental. Edge rate, loading and the filter reduce it further. A passive filter cannot restore the missing drive. |
| Shared PLL and two-diode mixer | Exact 512 MHz with a 962.5 MHz pump and a 2437 MHz C5 packet | JLC C71362 ADF4351 chip alone was $14.56 at one piece, or $0.91 per node shared by 16, plus reference, loop filter, PCB, buffers and distribution. |
| Shared PLL and fundamental mixer | Direct 1925 MHz LO for 512 MHz. Fewer high-order products to reject | See the [A20 mixer fixture, image frequencies and test plan](docs/hex64/A20-rf-only.md). The [ideal three-tone test](em/hex60/converter_check.py) checks ideal multiplication and filtering only. |
| Two independent Wi-Fi transmitters, beats and chirps | Measure offsets or move the interference pattern in a linear scene | A beat seen at a detector does not establish propagation at the difference frequency. Generate the low band before the object. Simultaneous TX needs calibrated phase control. |
| Pico 2 PIO, two PLLs and stereo ADC | Independent stepped-frequency instrument with a 12.5 kHz beat and reference channel | [Earlier $160–325 two-port plan](experiments/pio_rf/README.md) and [numerical test](experiments/pio_rf/bench.py). Separate instrument, outside the ESP-only build. |
| Native C5 CSI or experimental raw I/Q | No converter cost. Sweep supported 2.4 and 5 GHz channels, use OFDM bins, both polarizations and calibrated sequential capture | Missing frequencies cause delay ambiguities. Validate phase across channel changes with overlapping bins and a reference. The present 5.8 GHz patch has no demonstrated full-band match. Screen slots, stacked patches, bowties and tapered slots before a new layout. |

### Could a C3 replace the extra C5 or provide simultaneous reception?

One deferred cost-saving option is a shared ESP32-C3FH4 in a shielded fixture. The [C3 RF test tool](https://docs.espressif.com/projects/esp-test-tools/en/latest/esp32c3/development_stage/rf_test_items/wifi_non_signaling_test.html) supports a single-carrier tone. Verify the 2462 MHz setting, spectrum and available power into a load before using a splitter. The C3 can replace the pump radio in the 5180 − 2 × 2462 = 256 MHz example. Its [2.4 GHz radio](https://documentation.espressif.com/esp32-c3_datasheet_en.pdf) cannot replace the 5 GHz packet radio in that conversion. For a 2.4 GHz-only instrument, two C3 packet radios with a separate 1925 MHz shared LO and fundamental mixers could instead translate 2437 MHz to 512 MHz and back.

| Configuration | Simultaneous capability | Main limitation |
|---|---|---|
| Existing array, one TX and all other C5s receiving | Same-band transmission and reception at different locations | No measurement at the transmitting radio itself |
| One C3 pumping the converters, C5 measuring | Pump runs during either C5 TX or C5 RX | The pump occupies the C3 radio. It cannot also capture the return |
| C3 transmitting 2.4 GHz and C5 receiving 5 GHz, or reversed | Independent dual-band operation with separate RF paths | A linear reflection preserves frequency. The 5 GHz receiver needs a 5 GHz source or intentional translation |
| C3 transmitting and C5 receiving the same 2.4 GHz channel | Co-located bistatic measurement with separate antennas, or a reference via an attenuated tap | TX leakage can compress RX before digital subtraction. The existing H/V selector exposes one path at a time |
| C5 transmitting 2.4 GHz and dedicated C3 monitoring a wired tap | [C3 CSI](https://docs.espressif.com/projects/esp-idf/en/latest/esp32c3/api-guides/wifi-driver/wifi-vendor-features.html) on compatible packets or [experimental IQ](docs/hex64/A18-c3-iq-alignment-firmware.md) | A separate LO adds phase drift. This monitor cannot measure native 5 GHz or establish cross-node coherence by itself |

JLCPCB catalog snapshot, 28 December 2026, chip-only USD. C2858491 C3FH4 was $2.1881 at one versus $3.6327 for C54951940 C5HR8-V1.2. Replacing one shared pump saves $1.44 total. Adding one C3 per node costs $30.49 for 16, $54.65 for 32 or $384.05 for 256 before crystal, supply, RF routing, shielding and assembly. A wired SPI link and trigger can coordinate capture and offload buffering. They do not synchronize RF carrier phase.

A C3 coprocessor could collect a second band concurrently with the C5, handle USB logging, timestamp triggers or buffer data while the C5 captures. It can perform only one radio role at a time. A single shared pump keeps channel-to-channel oscillator differences smaller than independent per-node pumps. Running two receivers does not require local transmission.

For a co-located 2.4 GHz experiment, try H transmit and V receive, then reverse the feeds. This needs separate feed access and measures cross-polarized returns. With illustrative +10 dBm drive and 30 dB isolation, −20 dBm leaks into the receiver. A −90 dBm echo sits 70 dB below that leakage. Test antenna separation, a phase-adjusted cancellation tap before the LNA and digital subtraction of the residual. A clipped receiver loses information before software sees it.

Before adding a second radio per node, measure a terminated TX-to-RX path with adjustable isolation, then inject a known weak delayed copy. Check gain compression, packet recovery and differential phase with TX on versus off. Place isolation or analog cancellation before the receiver if needed. A single shared-antenna design also needs a simultaneous separation network. A transmit/receive switch alone cannot supply both directions. Keep A20 unchanged pending this test.

### Experiment that would justify building more

Use two measurement C5s and one common pump with a two-way splitter. First measure conversion loss, images and compression in both directions. Replace the low-band link with a calibrated attenuator and delay. Terminate both low-band ports to see whether direct 5 GHz leakage still delivers packets. Repeat after retuning, changing gain and warming up. Compare measured complex blank residuals with the change from a stationary phantom using a same-burst reference. The [lower-band study](results/tomography/phase_ring/README.md) showed why drift can dominate a small internal change even at favorable frequencies. If the measured signal cannot track the known attenuation and delay above the leakage floor, stop at two nodes.

## C5 raw I/Q: available on the test path, coherence still unproven

The C5 receive chain produces digital I/Q, and the 27 December RingLab update reports raw snapshots up to **80 MS/s** through the **undocumented capture engine** used by ESP-SDR. That is not ordinary Wi-Fi, a stable raw-I/Q API or a claim of 80 MHz analogue bandwidth. Separate upstream ZSDR work reports bounded hardware replay of **16,383 words** at 40 or 80 MS/s and vendor-test CW. This repository has not compiled or reproduced any of it.

The update is [archived unchanged](docs/references/ringlab-update-2026-12-27/RingLab-update.zip), and its capability ledger, phase-kit limits and prioritised software backlog are in [A17](docs/hex64/A17-ringlab-iq-software-backlog.md). Raw I/Q makes carrier-phase measurement and software calibration possible; it does **not** establish phase continuity across TX/RX switching, coherent multi-node transmit, simultaneous RX/TX, picosecond absolute accuracy or improved imaging resolution. The selected A16 geometry, MCU and sequential plan do not change.

The first test is not an imaging run. Use a terminated shielded fixture, start RX-only and verify capture depth, then use a second continuously observing receiver for TX→RX→TX tests. The phase-kit is RX→TX→RX only, host-tested only and has not been applied. The highest-value software experiments are raw-word retention with gain/clipping metadata; clock and phase tracking; DC/IQ calibration; phase-aligned averaging; empty/loaded and pilot cancellation; reciprocal A–B–A interpolation; per-path calibration; and only then model-based reconstruction using all calibrated frequency, polarisation and spatial data.

### ESP32-C3 pilot calibration experiment

The earlier software experiment targeted the **ESP32-C3**, because the open ESP-SDR C3 path already provides burst raw I/Q and `CAPPHASE`. [A18](docs/hex64/A18-c3-iq-alignment-firmware.md) documents the optional `IQALIGN` firmware command: it captures a known CW pilot, estimates phase/frequency and a shared-reference clock error, and returns the untouched raw words. The patch applies to ESP-SDR commit `18edfec...`; the estimator and command parser pass host tests. See the three-board guide above for the current build workflow.

The two-node host simulation uses the compiled C estimator at 80, 40 and 16 MS/s. It closes a synthetic clock-error range to **below 0.002 ppm**. Under the simulated noise, the data-only correlation range is **0.9685–0.9846** with phase/LO correction only and **0.9849–0.9859** after full clock resampling and phase correction. That is a model result, not a measurement. A single CW pilot still cannot establish an absolute cross-device trigger epoch; common capture start is assumed for the waveform check. The firmware and its tests are under [firmware/c3_iq_align](firmware/c3_iq_align/README.md).

![Host simulation of C3 IQ clock and phase alignment](renders/c3_iq_align_simulation.png)

> **Concept only.** A20 has 32 DRC violations and 18 unconnected items. Pin mapping, schematic, ERC, calibration, power, feed and matching design are unfinished. No physical ring or human imaging performance has been demonstrated. The 29 December Grok and Gemini reviews are in [A23](docs/hex64/A23-design-review-2026-12-29.md).
>
> **Previous prototypes:** the C3 64-node one-ring SAWAIZ at 1.221 m remains the scale-up geometry; HEX-A1b (48 × 23 = 1,104 nodes at 915.4 mm) and its Born/imaging tests remain the last completed RF/array reference. Neither is the selected desktop build.
>


[Navigation: A0](docs/hex64/A0.md) · [A1](docs/hex64/A1.md) · [A1b CAD/renders](docs/hex64/A1b-cad-renders.md) · [A2 coherence](docs/hex64/A2-coherent.md) · [A3 power/sensors](docs/hex64/A3-power-acoustic.md) · [A4 USB-C](docs/hex64/A4-usb-c.md) · [A5 synthetic test](docs/hex64/A5-synthetic-testpattern.md) · [A6 torso test](docs/hex64/A6-body-slice.md) · [A7 frequency sweep](docs/hex64/A7-frequency-sweep.md) · [A8 timing/motion](docs/hex64/A8-timing-motion.md) · [A9 sweep + multi-TX](docs/hex64/A9-frequency-sweep-multitx.md) · [A10 SAWAIZ review](docs/hex64/A10-sawaiz-review.md) · [A11 C3 scale-up](docs/hex64/A11-sawaiz-prototype.md) · [A12 C5 compact](docs/hex64/A12-c5-desktop.md) · [A13 60mm study](docs/hex64/A13-60mm-concentric-tile-study.md) · [A14 review](docs/hex64/A14-independent-review.md) · [A15 calibration](docs/hex64/A15-sequential-calibration.md) · [A16 ideal C5 unit](docs/hex64/A16-ideal-c5-unit.md) · [A17 I/Q + phase backlog](docs/hex64/A17-ringlab-iq-software-backlog.md) · [A18 C3 IQ alignment firmware](docs/hex64/A18-c3-iq-alignment-firmware.md) · [A19 working revision + full body](docs/hex64/A19-working-a16-and-fullbody.md) · [A23 design review](docs/hex64/A23-design-review-2026-12-29.md) · [C5 A20 desktop](#a20-rf-only-desktop) · [A19 in this README](#a19-working-revision-and-full-body-estimate) · [A12 compact](#a12-5660-compact-baseline) · [CAD and DRC](#cad-and-drc-status) · [Results](#model-results) · [Earlier renders](#earlier-a1b-renders) · [Synthetic test](#synthetic-test-pattern-and-reconstruction) · [Torso test](#torso-slice-with-tissue-dielectric-properties) · [Frequency sweep](#frequency-sweep-constraints) · [Multi-TX](#coherent-multi-tx-illumination) · [Timing and motion](#capture-timing-motion-and-superresolution) · [Reproduce](#reproduce-the-results)

## Status at a glance

| Area | Current SAWAIZ state |
|---|---|
| Prototype | A20 RF-only desktop, 16 nodes at 362.844 mm module-centre diameter |
| Geometry | 60 mm PCB, 64 mm housing, 64.4 mm pitch at the inward face |
| MCU / memory / RF ports | **C5HR8-V1.2**: QFN48, 8 MB in-package PSRAM, no in-package flash; 16 MB GD25Q128ESIG QIO flash on GPIO16–22/VDD_SPI; 21 usable GPIOs. ANT_2G pin 42, ANT_5G pin 48; separate antennas time-division multiplexed |
| 2.4 GHz RF | **42/22 mm hex ring on the 0.8 mm carrier, 5 mm above the active-board target face**; 5 mm air gap is part of the mode. OPENEMS baseline: 2.461 GHz n=1, Q≈32.2. Working revision adds a **second passive 42/22 mm ring** on its own carrier (`Gap2 = 8.1 mm` to the carrier face; modelled rings about 8.94 mm apart). Isolated-tile openEMS is broadside at 2.44 GHz but underconverged. Feed transition/matching open |
| 5.8 GHz antenna | **13 mm hex patch on the active-board target face**, inside the carrier's 22 mm aperture. Two BGS12WN6 SPDTs select band polarisations; no CAL throw. **Isolated-tile openEMS peaks 48° off the bore axis; on-axis is −10.5 dB and peak directivity 6.56 dBi.** That off-axis lobe is an unresolved design risk |
| Sensors | RF only. No magnetic windings, bridge, magnetometer or accelerometer |

| PSF | Baseline scalar horizontal FWHM **33.1 mm at 2.4 GHz / 13.9 mm at 5.8 GHz**; vertical resolution undefined for one ring. A19's 16 × 8/32 × 8 free-space two-point test splits at 57→55 mm (2.44 GHz) and 28→24 mm (5.8 GHz); larger ring did not improve torso/arm interior recovery |
| Raw I/Q and phase | ESP-SDR reports C5 receive I/Q up to **80 MS/s** through an undocumented capture engine; ZSDR reports bounded TX replay. Phase-kit RX→TX→RX is host-tested only. No TX→RX→TX bench result, coherent multi-node TX or picosecond-accuracy claim. See [A17](docs/hex64/A17-ringlab-iq-software-backlog.md) |
| C3 IQ timing firmware | Optional ESP-SDR C3 `IQALIGN` command plus host simulator at 80/40/16 MS/s. Host tests and a 12-trial simulation pass; **ESP-IDF builds passed, hardware validation outstanding**. See [A18](docs/hex64/A18-c3-iq-alignment-firmware.md) |
| Isolated tile pattern | Two-carrier working tile in openEMS: 2.44 GHz ring peak inward, **8.51 dBi**, rear −7.95 dB, but only −35.05 dB final energy at the 25,000-step stop (preliminary); 5.80 GHz patch peak **48° off inward**, on-axis −10.54 dB, rear −8.12 dB, **6.56 dBi**. Ideal PEC, no housing/neighbours/target. See [A19](docs/hex64/A19-working-a16-and-fullbody.md) |
| A16 tomography evidence | 16 × 8 and 32 × 8 **synthetic** torso/forearm studies: strong outline/transmission, weak interior (interior r .405 at 16 × 8, .393 at 32 × 8) and **no reliable bone pair**. Native chest32: one low-band H transmitter plus empty reference converged; relative complex change **0.3067**. High-band native timing run invalid; full 256-column native sweep not run |
| Full-body 64 × 32 | **Planning only:** 2,048 nodes, 4,096 ports, **1,372.413 mm** outer housing diameter, **1,803.296 mm** outer height, 12-tone ordered data 1.61 GB per array. The separate 512-port study uses a synthetic full-height body. See [A19](docs/hex64/A19-working-a16-and-fullbody.md) |
| CAD/renders | A20 SolidCraft module, ring and 16 × 8 stack, unchanged A19 housing prints, simplified Blender assembly views and KiCad renders |
| Active PCB | Concept only. 32 DRC violations and 18 unconnected items. No schematic or ERC. |
| Cost planning | [Bare PCB estimates](docs/manufacturing/A19-cost.md) still apply to the unchanged board sizes. Reprice the populated board separately. |
| Timing/data | 16-node one pol: 0.032–0.16 s per channel; four pol: 0.128–0.64 s; 4 × HT20 with four pol: 0.512–2.56 s. 1.2288 Mbit/s/node at 64 bins, 4 B, 10 scans/s |
| Hub/power | Power and reference distribution remain open. |
| Earlier tests | A5–A9 used the 48-node A1b layer/1,104-node ring models; the C3 64-node ring is the scale-up geometry. Neither is the C5 desktop |

## A20 RF-only desktop

The revised 60 mm carriers retain the two 42/22 mm radiators. The outer annulus is clear of windings.

![SAWAIZ C5 60/64 16-node desktop ring](renders/sawaiz_c5_60_desktop_ring.png)

The 16-node ring is **362.844 mm** across module centres. The PETG housing and spacing follow A19.

The C5HR8 includes 8 MB PSRAM. The board keeps a separate 16 MB QIO flash.

**Target-facing view** shows the passive ring and central 5.8 GHz patch with the front housing hidden.

![C5 A20 module target-facing carrier](renders/sawaiz_c5_60_module_front.png)

**Driven carrier rear** shows the 22 mm aperture and two feed posts.

![A20 driven carrier rear](renders/sawaiz_c5_60_carrier_rear.png)

**Radio face** shows the C5, external flash, two RF switches and USB-C with the cover open.

![C5 A20 module rear](renders/sawaiz_c5_60_module_rear.png)

Files: [A20 design](docs/hex64/A20-rf-only.md) · [A16 historical study](docs/hex64/A16-ideal-c5-unit.md) · [60/64 module SolidCraft](cad/SAWAIZ-C5-60-module.solidcraft) · [16-node ring SolidCraft](cad/SAWAIZ-C5-60-desktop.solidcraft) · [CAD generator](cad/sawaiz_c5_60_desktop.py) · [render script](blender/sawaiz_c5_60_renders.py) · [summary](results/sawaiz_ideal_design/summary.json) · [openEMS ring validation](results/sawaiz_ideal_design/openems_validation.json).

## A19 working revision and full-body estimate

[A19](docs/hex64/A19-working-a16-and-fullbody.md) added a second passive radiator and a printable housing. A20 retains the dimensions below and removes the magnetic hardware.

| Item | Committed A16 baseline | A19 working revision |
|---|---:|---:|
| Housing pitch | 64.0 mm | 64.4 mm (0.4 mm print clearance) |
| Row pitch | 55.426 mm | 55.772 mm |
| 16-node module-centre diameter | 328.053 mm | **362.844 mm** |
| Outer height, 8 rows | 461.880 mm | 464.305 mm |
| 2.4 GHz stack | one driven 42/22 mm ring | driven ring + second passive 42/22 mm ring |

The working stack is 5.0 mm air, 0.8 mm driven carrier, 0.035 mm copper, an
8.1 mm `Gap2`, 0.8 mm passive carrier, 0.035 mm copper and a 1.6 mm bezel:
16.37 mm inward reach. The modelled rings sit at 5.8 and 14.735 mm from the
active target face, about 8.94 mm apart. A16's ideal coupled-resonator estimate
asked for about 8.1 mm between rings, so this geometry is **not yet
re-optimised or full-wave verified for the intended 80 MHz match**.

### CAD, printable housing and the concept active board

![Concept C5HR8 active-board layout, front](renders/sawaiz_c5_60_hr8_pcb_front.png)

![Concept C5HR8 active-board layout, back](renders/sawaiz_c5_60_hr8_pcb_back.png)

The working tree now contains a 16 × 8 stack CAD, the top radiator shell and
bottom electronics cover as both SolidCraft and STL, and a concept KiCad 10
board embedding the C5HR8, 16 MB QIO flash, two BGS12WN6
SPDTs and USB-C. The A20 board has **32 DRC violations and 18 unconnected items**,
no ERC/schematic parity and still-provisional H8 flash pin assignments. It is
not orderable. The prints have not been produced or fit-tested.

Files: [working module](cad/SAWAIZ-C5-60-module.solidcraft) · [16 × 8 stack](cad/SAWAIZ-C5-60-stack8.solidcraft) · [top STL](cad/print/TopRadiatorShell.stl) · [bottom STL](cad/print/BottomElectronicsCover.stl) · [concept PCB](cad/SAWAIZ-C5-60-HR8.kicad_pcb) · [DRC](cad/sawaiz-c5-60-hr8-drc.json) · [checks](checks_sawaiz_c5_60.py).

### Isolated two-carrier tile pattern

![A16 isolated single-tile patterns at 2.44 and 5.80 GHz](results/a16_pattern/pattern.png)

The model is one ideal-PEC tile with two 60/22 mm carriers, the driven ring at
5.8 mm and the passive ring at 14.735 mm, a 13 mm patch, nominal FR4, a 1 mm
mesh and no housing, neighbours, coils, switches or target. At 2.44 GHz the
ring peaks on the inward axis at **8.51 dBi** with the rear at −7.95 dB, but the
run stopped at −35.05 dB (step 24,681 of the 25,000 limit), short of the −40 dB
target: **preliminary**. At 5.80 GHz the patch peaks **48° off the inward axis**
at 6.56 dBi; the bore axis is **−10.54 dB** below that peak and the rear is
−8.12 dB. The high-band result reached −41.08 dB at 15,690 steps.

**The 5.8 GHz off-axis lobe is a design risk.** The current patch does not
radiate broadside into the target. It has not been separated from the effects
of the omitted housing/neighbours, and the 13 mm patch feed is still a single
50 Ω probe. The imaging sweeps below use these isolated H pattern magnitudes;
their high-band interior results inherit this risk.

Files: [pattern report](results/a16_pattern/README.md) · [metrics](results/a16_pattern/metrics.json) · [low CSV](results/a16_pattern/low.csv) · [high CSV](results/a16_pattern/high.csv) · [geometry/logs](results/a16_pattern) · [plotter](em/hex60/plot_a16_pattern.py).

### 16 × 8 and 32 × 8 synthetic tomography

![Updated A16 16 × 8 interlayer Born-TV benchmark](renders/a16_16x8_3d_interlayer.png)

The updated 16 × 8 array has 128 nodes, a 181.42 mm PCB radius, 55.772 mm row
pitch and alternating 11.25° row rotation. Adjacent rows dominate the useful
inter-layer scattered energy; more distant row pairs add little. The direct
path is still tens of dB above the modelled scatter. The figure is a scalar
Born-TV algorithm benchmark with synthetic fields, 20 dB SNR and 0.5°/0.5 %
calibration error, not a native full-wave reconstruction.

![A16 16 × 8 synthetic forearm slices](results/tomography/a16_arm/forearm.png)

![Free-space two-point lateral response for 16 × 8 and 32 × 8](results/tomography/focus32/resolution.png)

| Synthetic test | Result |
|---|---|
| Forearm transmission | r .739 at 2.4 GHz, .713 at 5.8 GHz, .734 pooled; interior r only **.227** |
| Phase + magnitude / nonlinear joint fit | Interior r **.409 / .424**; bones about 28 mm apart, no reliable two-bone pair |
| Larger 32 × 8 ring | Whole-volume .842, interior **.393** (16 × 8: .405); free-space split only 57→55 mm at 2.44 GHz and 28→24 mm at 5.8 GHz |
| 5.8 GHz torso sampling | Only **12 of 7,790** qualified tissue chords above three times the synthetic noise; torso interior r −0.092 |
| More TX / chirps / averaging | No reliable interior or bone recovery; 64 averages gave pooled .232; 2/4/8-TX sweeps did not beat the sequential interior .442 |

These are outline/transmission successes with weak interior and bone evidence.
They do not establish clinical imaging, 3-D resolution or high-band
credibility. Details and controls are in [the forearm report](results/tomography/a16_arm/README.md), [the bone/nonlinear report](results/tomography/a16_bones/README.md) and [the array comparison](results/tomography/focus32/README.md).

### Native chest32: one low-band transmitter

![Native one-transmitter receiver fields and loaded-minus-empty response](results/tomography/focus32/openems32/receivers.png)

One H-polarized ideal field source at device 128 was simulated for the 32 × 8
torso and empty bore using 3.07 million FDTD cells. The low-band runs converged
at 616 and 632 steps, and the relative complex field change over 255 receivers
at 2.44 GHz is **0.3067**. The source is an ideal field box, not the A16
tile/PCB, so this is a torso propagation check, not antenna validation. The
high-band sample is **not usable for fields**: it was cut to 256 steps, ended
near −6 dB at step 248 and has no empty reference. Only one of 256 transmitter
columns exists. See [the native report](results/tomography/focus32/openems32/README.md).

### 64 × 32 full-body planning estimate

Applying the working A16 pitch, inward reach and housing depth to **64 positions
per ring × 32 rows = 2,048 nodes** gives the following planning geometry.
Nothing at this scale has been meshed, reconstructed or built.

| Quantity | Estimate |
|---|---:|
| H+V ports | 4,096 |
| Front clear diameter | **1,312.473 mm** |
| Module-centre diameter | **1,345.213 mm** |
| Outer housing diameter | **1,372.413 mm** |
| Row-centre span / outer envelope height | 1,728.933 mm / **1,803.296 mm** |
| Ordered links per tone, four H/V paths | **16,769,024** (8,384,512 reciprocal) |

The 32 rows give a 1.803 m outer envelope including the half-module caps; a
1.80 m body is at the limit, so the illustrative mannequin is scaled to 1.73 m.
For a 600 × 360 × 1,800 mm ellipsoidal body (no arms), a 10 mm grid has
**303,537 voxels** (about 1.2 MB float32) and a 5 mm grid **2,442,165 voxels**
(about 9.8 MB). Displaying that volume is cheap; producing trustworthy fields
and reconstructing it is the hard part.

![64 × 32 full-body geometry: plan and front elevation](renders/sawaiz_fullbody_64x32_geometry.png)

![Illustrative 64 × 32 full-body concept poster](renders/sawaiz_fullbody_64x32_concept.png)

*Illustrative geometry concept — not a simulated or reconstructed scan. Each
node is simplified; the detailed PCB, second ring, switches and electronics
are not in the render.*

| Planning item | 64 × 32 estimate |
|---|---|
| 12-tone ordered / reciprocal complex data | **201,228,288** readings, **1.610 / 0.805 GB** complex64; three synthetic arrays 4.829 / 2.415 GB |
| 162-tone ordered / reciprocal complex data | 2,716,581,888 readings, **21.733 / 10.866 GB**; three arrays 65.198 / 32.599 GB |
| Fast 12-tone torso forward | **57.6 s** (N² scaling from 0.8997 s at 256 nodes; code estimate, 8 GB memory fit not established) |
| Native low-band FDTD, H-only torso + empty per TX | About **36.5 min per transmitter**; **≈1,245.5 h (51.9 days)** for 2,048 TX pairs, cell-scaled |
| Native high-band FDTD | Existing 256-step run is invalid; cell-scaled minimum **≈2.97 h for one torso**, not a run |
| Illustrative Blender render | 1600 × 2000 at 64 samples, **57.2 s internal / 60 s wall** on M3 Metal; poster 1600 × 2624; rendering only |
| Scan slot time, slot-rate only | 12 tones: **3.28–16.38 min**; 162 tones: **44.24–221.18 min** at 500–100 slots/s, excluding calibration/comms/motion |

The low-band FDTD extrapolation needs about 25.4 million cells; the high-band
timing geometry would be about 156 million cells (10.09×) and still lacks a
valid full-pulse run. The 12-tone ordered array alone is 1.61 GB, so the fast
estimate is not a demonstrated memory fit on the 8 GB local host. The full
derivation, assumptions and limits are in [A19 §4](docs/hex64/A19-working-a16-and-fullbody.md), the [folder notes](results/fullbody_64x32/README.md) and the [machine-readable summary](results/fullbody_64x32/summary.json).

**Bottom line:** a 64 × 32 full-body array is an architecture study, not the
next bench step. It implies a 1.37 m × 1.80 m enclosure, 2,048 transmitters and
weeks of native low-band FDTD for the present firing pattern. The next useful
work is still module calibration/coherence, the 5.8 GHz pattern and feed, and a
validated second ring — not assembling the full-body array.

## A12 56/60 compact baseline

The previous A12 desktop used **one ring of 16 C5 modules** with the full magnetic front end and a 56 mm PCB / 60 mm housing. Its 31.1 mm solid two-feed patch stack and A12 passive board are retained as the compact comparison, not the selected new geometry. The A12 band split used `ANT_2G` (pin 42) and `ANT_5G` (pin 48) with **two BGS13SN8 SP3Ts** (two feed throws plus CAL each). The two bands are **time-division multiplexed**, not simultaneous, and the C5's single 1T1R chain selects the two polarities sequentially. A duplexer plus one dual-band antenna was not used.

![SAWAIZ C5 16-node desktop ring](renders/sawaiz_c5_desktop_ring.png)

**C5 module, target-facing side (front housing removed)** — the added 5.8 GHz patch is the small central hexagon with two orthogonal feed markers; the copper rings are the three-turn TX coil and one-/five-turn pickup loops:

![C5 module with the dedicated 5.8 GHz patch and magnetic coil rings](renders/sawaiz_c5_module_front.png)

**C5 module, radio/outward face** — the ESP32-C5 LGA48 package is the larger square near the right; the MMC5983MA (top), H-bridge (left), switch and USB-C remain:

![C5 module rear with C5, magnetometer, H-bridge, radio and USB-C](renders/sawaiz_c5_module_rear.png)

The 5.8 GHz patch is sized first-order at **13.0 mm across flats** for the 5.8 GHz band using the existing 1.2906 mm FR4 model. The radial order in projection is **5 GHz inside (13 mm), 2.4 GHz larger around/behind it (31.1 mm), then the pickup/TX loops out to the 56 mm PCB edge**. The 2.4 GHz patch is directly behind the 5 GHz patch, not a single-plane annulus; the loops start at 42.4 mm across flats and the 2.4 GHz patch ends at 31.1 mm, so the order fits without moving the C3 2.4 GHz design. **This placement is a concept**: the 5 GHz feed has to cross the passive-board stack, and the 2.4 GHz patch/ground interaction is not yet modelled. The C5 board is not laid out; the existing C3 board cannot be reused.

Scalar horizontal PSF for both the A16 64 mm-pitch ring and the A12 60 mm compact ring: **33.1 mm at 2.4 GHz** (80 MHz) and **13.9 mm at 5.8 GHz** (5.725–5.875 GHz; essentially the same at 20/40 MHz channel bandwidths in this model). A single ring has no vertical resolution. The 5 GHz result is a scalar model, not a full-wave or two-target measurement; 64 mm module pitch is ~1.2λ at 5.8 GHz and the actual array-pattern/grating-lobe behaviour needs checking.

C5 facts used here: 5.180–5.885 GHz coverage, 802.11n 20/40 MHz (802.11ax 20 MHz only), separate ANT_2G/ANT_5G ports, 29 GPIOs in the series (21 usable on the selected HR8), six 12-bit ADC1 channels, 6 × 6 mm package, USB Serial/JTAG. The selected **C5HR8-V1.2** is QFN48 with **8 MB in-package PSRAM and no flash**; the external QIO flash is **16 MB GD25Q128ESIG**. The C5 external-flash limit is 32 MB. The previous A12 C5HF4 is LGA48 with 4 MB in-package flash, no PSRAM and 22 usable GPIOs; C5NF8R2LA has both memories in-package but only 2 MB PSRAM and is not mass production in datasheet v1.5. The SDR/CSI firmware does not require PSRAM; the HR8 choice adds memory headroom at the cost of one external flash and one GPIO. See [A16 §2](docs/hex64/A16-ideal-c5-unit.md), [A12 memory variants](docs/hex64/A12-c5-desktop.md#esp32-c5-memory-variants), the [ESP32-C5 datasheet](https://documentation.espressif.com/esp32-c5_datasheet_en.pdf), [C5 hardware design guidelines](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c5/esp-hardware-design-guidelines-en-master-esp32c5.pdf) and [ESP-SDR chip table](https://github.com/ESPARGOS/esp-sdr).

Cost planning: the supplied C3 BOM is $6.588/node. Replacing the $1.75 C3 line with C5HF4 (LCSC C54951939, seen at $3.02–3.36 depending on tier) and adding a second $0.30-class SP3T gives about **$130.59–$136.01 for 16 nodes**, before 5 GHz match/feed hardware, extra layers, hubs, cables, shipping, taxes, labour and optional amplifiers. This is a planning snapshot, not a quote.

Files: [A12 C5 desktop design note](docs/hex64/A12-c5-desktop.md) · [A11 C3 64-node scale-up](docs/hex64/A11-sawaiz-prototype.md) · [C5 desktop SolidCraft](cad/SAWAIZ-C5-desktop.solidcraft) · [C5 module SolidCraft](cad/SAWAIZ-C5-module.solidcraft) · [C5 CAD generator](cad/sawaiz_c5_desktop.py) · [C5 render script](blender/sawaiz_c5_renders.py) · [C5 analytical summary](results/sawaiz_c5/summary.json).

Reproduce the C5 desktop:

```sh
.venv/bin/python cad/sawaiz_c5_desktop.py detail
.venv/bin/python cad/sawaiz_c5_desktop.py ring
.venv/bin/python sawaiz_c5_analysis.py
.venv/bin/python checks_sawaiz_c5.py
blender -b -P blender/sawaiz_c5_renders.py -- renders rear
blender -b -P blender/sawaiz_c5_renders.py -- renders front
blender -b -P blender/sawaiz_c5_renders.py -- renders ring
```

## Reference 60 mm concentric tile — basis for A16

The supplied [SAWAIZ_60mm.pdf](docs/hex64/SAWAIZ_60mm.pdf) is an antenna/coil study for a **60 mm-across-flats tile**: a 14 mm central 5 GHz patch, a 42/22 mm 2.4 GHz ring, a 3-turn TX coil at 58 mm outer-trace centreline, a 5-turn RX coil at 56 mm, and trial H/V feeds. It omits feeds, matching, components and mounting. The detailed check is in [A13](docs/hex64/A13-60mm-concentric-tile-study.md), with results in [summary.json](results/sawaiz_60mm_study/summary.json).

| Check | Result |
|---|---|
| Coil clearances | TX 3-turn outer edge 58.38 mm (0.81 mm to board edge); RX 5-turn outer edge 56.18 mm (1.91 mm) |
| TX/RX overlap | **0.72 mm** across flats in projection; the PDF's L1/L4 split is needed. |
| 2.4 GHz ring modes | n=1 pair **1.31 GHz**; next pair n=2 at **2.59 GHz**, which has a **broadside null** and is not a target-facing 2.4 GHz solution. [A16](docs/hex64/A16-ideal-c5-unit.md) moves n=1 into band by air-suspending the ring. |
| 5 GHz patch | 14 mm gives ≈5.39 GHz on the current 1.2906 mm FR4 stack; 13 mm gives ≈5.79 GHz. Choose 5.4 vs 5.8 GHz before freezing it |
| Aperture | 2.4 ring copper area +32.3 % vs the 31.1 mm solid patch; 5 GHz patch area +16.0 %; RX five-turn area +46 % vs the old five-turn (or +21 % vs the old five-turn plus one-turn), TX +18 % |
| Component/mechanical | 60 mm board does not fit the current 60 mm housing (56 mm PCB opening); a 2 mm wall gives 64 mm module and **≈328 mm** 16-node ring diameter. Annulus inside the RX inner edge ≈929 mm², but the PDF omits C5/switches/mounting placement |
| Switches | two identical **BGS12WN6** 0.05–9 GHz SPDT switches are active parts; SPDT has no CAL throw, so a separate calibration provision is required |
| Cost planning | selected A16 60/64 with C5HR8 + 16 MB flash: **$148.07–$164.06** for 16 nodes; HF4 60/64 reference $130.58–$144.65; A12 compact $127.07–$141.13. The A13 60 mm study (dropping the passive board) was $130.10–$135.53 before SPDT price differences. Excludes optional stack, calibration provision, feed/matching, hubs/cables/taxes/assembly |

**Assessment:** the PDF is not a drop-in module. Its 2.4 ring must be air-suspended to use n=1, and the 14 mm patch is a lower-5 GHz element. [A16](docs/hex64/A16-ideal-c5-unit.md) is now the selected 60/64 geometry: a required 0.8 mm suspended ring carrier, a 13 mm 5.8 GHz patch on the active board, and a 0.8 mm RX baseline (with 0.4 mm as the raw-signal/coil-noise compromise). The A12 56/60 design remains the compact historical baseline. A16 is in concept CAD, not a fabrication release.

## OpenEMS validation renders

These plots use the **raw openEMS port data**, not the analytical PSF or two-pole curves. The runs are 50 Ω lumped-probe checks with no matching, switches, coils or housing; they validate specific questions, not the complete C5 tile. The [ring figure](renders/openems_ring_validation.png) and [patch figure](renders/openems_patch_mesh.png) are generated by [openems_validation_figures.py](openems_validation_figures.py) from [openems_curves.npz](results/sawaiz_ideal_design/openems_curves.npz).

![OpenEMS suspended 2.4 GHz ring S11, input impedance, resonance fit and H-to-V coupling](renders/openems_ring_validation.png)

*2.4 GHz validation:* the H-port is deliberately unmatched, so the raw S11 is near 0 dB at the target. The high-Z pole in input resistance and the zero crossing in reactance are the n=1 evidence: openEMS finds **2.461 GHz, Q≈32.2** for the 0.8 mm carrier over 5 mm air. The H-to-V probe coupling is **−52.6 dB at 2.44 GHz**. The extraction uses the PDF V probe at (0,18.5); the selected V feed is the symmetric (0,16).

![OpenEMS 13 mm 5.8 GHz patch S11, input impedance and mesh sensitivity](renders/openems_patch_mesh.png)

*5.8 GHz check:* the 13 mm patch alone has an apparent parallel pole of **5.137 GHz on a 1 mm mesh** and **5.514 GHz on a 0.5 mm mesh**. It is still converging toward the scalar 5.79 GHz estimate and is probe-loaded. It is a feed/mesh check, not a final 5.8 GHz validation. The scalar 13 mm width is retained; the raw 14 mm element is a lower-5 GHz design.

The exact setup, fits, limitations and the selected 60/64 versus 56/60 geometry are in [A16](docs/hex64/A16-ideal-c5-unit.md).

## Previous SAWAIZ C3 64-node one-ring scale-up

This was the selected prototype before the C5 desktop change: **one 64-node C3 ring** with the full magnetic front end added to every module. The RF part keeps the existing optimised two-feed hex patch stack and the BGS13SN8 SP3T (two feed throws plus CAL); the update's SPDT function is provided by the two feed throws. No new antenna geometry or full-wave solve is claimed. It remains the larger scale-up geometry.

![SAWAIZ 64-node one-ring prototype](renders/sawaiz_ring.png)

**Module, radio/outward face** — the gold MMC5983MA is at the top of the green PCB, the H-bridge is on the left, the ESP32-C3 radio/switch on the right and the USB-C receptacle/cable at the rear-bottom:

![SAWAIZ module rear with magnetometer, H-bridge, radio and USB-C](renders/sawaiz_module_rear.png)

**Module, target-facing side (front housing removed for clarity)** — three copper turns for the TX coil and the concentric one-turn/five-turn pickup loops around the passive-board annulus. The rings are concept envelopes, not routed tracks; all are shown in copper because no layer/return assignment has been made:

![SAWAIZ module magnetic coil and pickup-loop side](renders/sawaiz_module_front.png)

The one-ring scalar PSF is 32.1 mm horizontally; it has **no vertical/elevation resolution**. The full magnetic front end is modelled as envelopes only: **no SAWAIZ PCB layout, schematic/ERC, pin map, current limit, amplifier, magnetic simulation or bench data exists yet**. The ADC1/pin budget, 100 mA coil current limit, pickup-loop gain and 0.56 nT vs 40 nT noise case remain the A10/A11 gates. The supplied cost is $6.588/node, $421.63 for 64 nodes, with the omissions listed in [A11](docs/hex64/A11-sawaiz-prototype.md).

Files: [A11 C3 scale-up decision](docs/hex64/A11-sawaiz-prototype.md) · [A10 review](docs/hex64/A10-sawaiz-review.md) · [supplied update](docs/hex64/SAWAIZ-update-2026-12-27.md) · [cost CSV](docs/manufacturing/sawaiz-estimated-costs-2026-12-27.csv) · [one-ring SolidCraft](cad/SAWAIZ-ring.solidcraft) · [module SolidCraft](cad/SAWAIZ-module.solidcraft) · [CAD generator](cad/sawaiz_ring.py) · [render script](blender/sawaiz_renders.py) · [analytical summary](results/sawaiz/summary.json).

Reproduce the C3 64-node scale-up geometry/render/analysis files:

```sh
.venv/bin/python cad/sawaiz_ring.py detail
.venv/bin/python cad/sawaiz_ring.py ring
.venv/bin/python sawaiz_analysis.py
.venv/bin/python checks_sawaiz.py
blender -b -P blender/sawaiz_renders.py -- renders rear
blender -b -P blender/sawaiz_renders.py -- renders front
blender -b -P blender/sawaiz_renders.py -- renders ring
```

## Earlier HEX-A1b physical baseline (48-node reference)

**Historical note:** A1b was the physical baseline through A9. On 27 December 2026 the selected prototype moved to the SAWAIZ C3 64-node one-ring geometry and then to the **C5 16-node desktop**; A16 60/64 is now the selected geometry. The A1b CAD, active-board draft and 48-node/1,104-node models are retained as the last completed reference, not the selected build. See [A16](docs/hex64/A16-ideal-c5-unit.md), [A12](docs/hex64/A12-c5-desktop.md) and [A11](docs/hex64/A11-sawaiz-prototype.md).

A1b replaces the earlier 52 mm housing / 48 mm PCB A1 target for the physical build. The existing Mag60D radio placement (ESP32-C3, crystal/clock, switch, passives, USB-C) needs the original 60 mm housing / 56 mm PCB to fit; the 52/48 variant is retained as a cost comparison. A1b therefore costs about one-third more PCB and housing area than A1: PCB area rises from 1,995 to 2,715 mm² (+36%) and housing area from 2,342 to 3,118 mm² (+33%).

| Parameter | HEX-A1b |
|---|---:|
| Housing / PCB across flats | 60 mm / 56 mm |
| PCB thickness | 1.6 mm |
| Driven / passive patch | 31.1 mm / 31.1 mm across flats |
| Driven-to-passive copper gap | 6.0 mm |
| Feed | Two orthogonal slant probes at ±45°, radius 8.0 mm |
| Nodes per ring / rows | 48 / 23 |
| Staggered row pitch | 51.9615 mm, alternating rows offset by half a pitch |
| Row-centre span | 1.143 m |
| Housing envelope height | 1.212 m |
| Ring diameter (module centres) | 915.4 mm |
| Total nodes | 1,104 |
| Scalar PSF, horizontal / vertical | 38.1 mm / 41.3 mm |
| First equal two-target split | 68 mm vertical / 64 mm horizontal |
| Active board size / outline | 56 mm hexagon across flats |

### Layer stack and RF architecture

The 4-layer stack is used **flipped** so the driven patch sits on the inward-facing side while the radio faces outward in the annulus:

- **F.Cu** — ESP32-C3, switch, matching network and passives in the annulus; USB-C on the rear/outward side.
- **In1** — solid ground.
- **In2** — local routing only in the annulus; kept clear under the driven patch.
- **B.Cu** — 31.1 mm driven hex patch facing the target; the passive patch is on a separate 56 mm passive board across the 6 mm air gap.

The patch-to-In1 separation is **1.2906 mm** in the nominal JLC04161H-7628 stack. This is a 1.6 mm four-layer build, not the six-layer JLC06161H-3313 stack that was also evaluated. Six layers would change the patch height and passive loading, and is not needed for the annulus routing. See [A1](docs/hex64/A1.md) for the stack comparison and [A0](docs/hex64/A0.md) for the blocking-layout finding that drove the annulus architecture.

The patch feed is a **BGS13SN8 SP3T** with two feed throws and one calibration throw. It is a polarization/feed selector, not a phase shifter: coherent phase and amplitude control must come from the ESP32 baseband plus a shared reference and per-channel calibration.

### Local 40 MHz crystal fallback

A1b adds the local-clock fallback for normal USB-C host/cable operation:

- **Y1** 3225 four-pin 40 MHz crystal at module-relative (23, −8).
- **C40 / C41** 0402 load capacitors at (19.8, −8) and (26.2, −8).
- XP/XN routed to U1 pads 30 and 29, with GND vias at the crystal/capacitor ground pads.
- The private reference components **U4, L21, L22, C21, C22, C14 and C15** and the CLK± / RF± / REF tracks were removed to free the area and avoid conflicting clock/RF paths.
- The calibration network (R11–R13/C16) is retained. The board's component values now read `40 MHz 3225` and `15pF C0G 0402`; confirm the chosen crystal's load capacitance and adjust C40/C41 before fabrication.

This fallback is **not** a coherence solution. A local crystal lets a module run normally from an ordinary USB-C host, but each crystal has its own phase and drift. The shared clock/reference, controlled-length distribution and calibration still have to come from the ring hub/backplane; see [A2](docs/hex64/A2-coherent.md). In the current A1b board the private external-reference interface is removed, so coherent operation is explicitly deferred.

### USB-C: data on normal USB, port tangent to the ring

USB-C carries **digital measurement/control data** on normal USB 2.0 D+/D− (ESP32-C3 native USB Serial/JTAG, full speed, 12 Mbit/s) and 5 V power, not the phase reference. Phase reference and clock are physical signals and need a shared distribution; they are not reconstructed from USB packets.

- **J1** is on the rear face, centred at relative z = −24 mm (KiCad y = −24 mm), rotated so its mating axis is **−X**: tangent to the ring rather than pointing out of a radial edge.
- The rear housing has a narrow cutout at x = −16.5 mm, z = −24 mm, approximately **6.5 × 8 × 10 mm**, so the plug and cable can enter from the side and be routed tangentially around the ring.
- Normal-USB-C fallback uses VBUS/GND, CC1/CC2 with 5.1 kΩ Rd resistors, and D+/D−. SBU/SuperSpeed lines are not relied on, so ordinary USB 2.0 cables/hosts work.
- The cable is modelled in [RingLab-HEX-A1b-detail.solidcraft](cad/RingLab-HEX-A1b-detail.solidcraft), the cutaway and the ring-sector renders. The full ring shows the USB-C receptacle on every module but not 1,104 separate cables.
- A1b models a USB-C receptacle **per module**. The earlier cost study recommends a hub/backplane link for production because 1,104 receptacles and cables add roughly $750–850 in connectors alone plus harness and assembly. That is an open architecture/cost decision, not yet resolved; see [A3](docs/hex64/A3-power-acoustic.md) and [A4](docs/hex64/A4-usb-c.md).

![HEX-A1b full ring: 48 nodes by 23 rows, with the rear/annulus view and a USB-C receptacle on every module](renders/hex_a1b_full_ring.png)

## Earlier A1b renders

These are the historical A1b renders, not the selected SAWAIZ build. All four were produced headlessly on **Chimera** with Blender 5.1.1, Cycles and **OptiX on an RTX 3070**, using [hex_a1b_renders.py](blender/hex_a1b_renders.py). They match the A1b SolidCraft dimensions. The full-ring scene omits the front/passive stack for tractability; the SolidCraft assembly contains all 9,936 bodies.

**Module cutaway** — a front quadrant is cut away to show the passive stack, 31.1 mm driven hex patch and the tangential USB-C plug/cable at the rear-left:

![HEX-A1b module cutaway with the patch stack and USB-C cable](renders/hex_a1b_module_cutaway.png)

**Exploded module** — front housing, passive patch/PCB, driven patch, active PCB, radio/switch region, rear housing and USB-C stack:

![HEX-A1b exploded module showing the 4-layer patch stack and rear radio housing](renders/hex_a1b_module_exploded.png)

**Ring sector** — 8 nodes × 3 rows with USB-C receptacles and the cable on one module, showing the tangential routing:

![HEX-A1b ring sector with a tangential USB-C cable](renders/hex_a1b_ring_sector.png)

**Full ring** — 48 nodes × 23 rows, 915.4 mm module-centre diameter, 1.212 m housing envelope:

![HEX-A1b full ring with 1,104 hex modules](renders/hex_a1b_full_ring.png)

```sh
# script is copied to Chimera, then run there:
"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe" -b -P hex_a1b_renders.py -- <output_dir> cutaway
# modes: detail, cutaway, exploded, sector, full
```

Other Blender entries: [script](blender/hex_a1b_renders.py) · [full ring render](renders/hex_a1b_full_ring.png) · [sector](renders/hex_a1b_ring_sector.png) · [cutaway](renders/hex_a1b_module_cutaway.png) · [exploded](renders/hex_a1b_module_exploded.png).

## CAD and DRC status

| File | Purpose / state |
|---|---|
| [SAWAIZ-C5-60-desktop.solidcraft](cad/SAWAIZ-C5-60-desktop.solidcraft) | **Selected prototype:** one 16-node C5 desktop ring, 60/64 geometry, 24 envelope bodies/module; ring/carrier, patch, switches, feeds and coils are concept geometry |
| [SAWAIZ-C5-60-module.solidcraft](cad/SAWAIZ-C5-60-module.solidcraft) | Selected 60/64 module plus USB-C cable |
| [sawaiz_c5_60_desktop.py](cad/sawaiz_c5_60_desktop.py) | Selected 60/64 SolidCraft generator; `detail` and `ring` modes |
| [sawaiz_ideal_design.py](sawaiz_ideal_design.py) / [summary.json](results/sawaiz_ideal_design/summary.json) | A16 modes, suspended-stack/quasi-static fits, openEMS fits, band estimates, coil FOMs and cost |
| [openems_validation_figures.py](openems_validation_figures.py) / [openEMS curves](results/sawaiz_ideal_design/openems_curves.npz) | A16 openEMS S11/impedance/coupling and patch mesh-sensitivity figures |
| [SAWAIZ-C5-desktop.solidcraft](cad/SAWAIZ-C5-desktop.solidcraft) | Historical A12 56/60 compact ring, 24 envelope bodies/module |
| [SAWAIZ-C5-module.solidcraft](cad/SAWAIZ-C5-module.solidcraft) | Historical A12 compact module plus USB-C cable |
| [sawaiz_c5_desktop.py](cad/sawaiz_c5_desktop.py) | Historical A12 generator; `detail` and `ring` modes |
| [sawaiz_c5_analysis.py](sawaiz_c5_analysis.py) / [summary.json](results/sawaiz_c5/summary.json) | C5 16-node desktop geometry, 2.4/5.8 GHz PSFs, patch size, timing/data and cost model |
| [sawaiz_c5_60_renders.py](blender/sawaiz_c5_60_renders.py) | Selected A16 rear/front/carrier-rear and full-ring Blender renders |
| [sawaiz_c5_renders.py](blender/sawaiz_c5_renders.py) | Historical A12 rear/front/module and full-ring Blender renders |
| [SAWAIZ-ring.solidcraft](cad/SAWAIZ-ring.solidcraft) | Previous C3 64-node one-ring scale-up, 20 envelope bodies/module |
| [SAWAIZ-module.solidcraft](cad/SAWAIZ-module.solidcraft) | Previous C3 module plus USB-C cable (magnetic envelopes) |
| [sawaiz_ring.py](cad/sawaiz_ring.py) | Previous C3 one-ring/module SolidCraft generator |
| [sawaiz_analysis.py](sawaiz_analysis.py) / [summary.json](results/sawaiz/summary.json) | One-ring geometry, horizontal PSF, timing/data and cost planning model |
| [sawaiz_renders.py](blender/sawaiz_renders.py) | SAWAIZ rear/front/module and full-ring Blender renders |
| [RingLab-HEX-A1b.solidcraft](cad/RingLab-HEX-A1b.solidcraft) | Historical 48 × 23 = 1,104-module ring, 9,936 bodies |
| [RingLab-HEX-A1b-detail.solidcraft](cad/RingLab-HEX-A1b-detail.solidcraft) | Historical A1b module plus a five-segment USB-C cable and plug overmoulds |
| [HEX-A1b-active.kicad_pcb](cad/HEX-A1b-active.kicad_pcb) | Historical A1b 56 mm hex active-board draft: annulus radio, 31.1 mm B.Cu patch, radius-8 feeds, local crystal, tangent USB-C |
| [hex-a1b-active.txt](cad/hex-a1b-active.txt) | Historical A1b KiCad DRC report |
| [HEX-tile.kicad_pcb](cad/HEX-tile.kicad_pcb) / [HEX-passive.kicad_pcb](cad/HEX-passive.kicad_pcb) | A0 antenna tile and passive resonator, both 56 mm / 31.1 mm, **DRC clean (0 violations, 0 unconnected)** |
| [RingLab-HEX-A1.solidcraft](cad/RingLab-HEX-A1.solidcraft) | Earlier 52 mm housing / 48 mm PCB, 48 × 25 = 1,200-node cost comparison |
| [RingLab-HEX64.solidcraft](cad/RingLab-HEX64.solidcraft) | Earlier A0 64 × 23 = 1,472-node assembly |
| [hex_a1b_solidcraft.py](cad/hex_a1b_solidcraft.py) | A1b SolidCraft generator (mode `detail` adds the cable) |
| [hex64.py](cad/hex64.py) / [hex_solidcraft.py](cad/hex_solidcraft.py) / [hex_a1_solidcraft.py](cad/hex_a1_solidcraft.py) | A0 and A1 board/assembly generators |
| [hex_analysis.py](hex_analysis.py) / [summary.json](results/hex/summary.json) / [trade.csv](results/hex/trade.csv) | Reproducible cavity, stack, polarization and PSF models |

There is **no SAWAIZ or C5 KiCad active-board file**. The C5 MCU, separate antenna matching, 5.8 GHz feed, magnetic parts, coils, pin map and current-limit circuit have not been laid out. The A1b board below is historical and must not be treated as the new prototype board.

### Historical A1b active board: not orderable

The historical A1b active board was adapted from the Mag60D Tile. It has:

- a 56 mm hex outline and a 31.1 mm driven hex patch on B.Cu;
- the two PATCH feed vias moved from radius 5.37 mm to **radius 8 mm at ±45°**;
- the local 40 MHz crystal and load network routed to U1;
- USB-C moved to the rear face with the mating axis tangent to the ring.

KiCad DRC currently reports **19 violations and 19 unconnected pads**:

- copper edge clearance: 13;
- silkscreen clipped by board edge: 1;
- silkscreen over copper: 1;
- dangling tracks: 3;
- dangling via: 1;
- unconnected: D+ ×2, D− ×2, CCA, CCB, VBUS ×4, GND ×7, 3V3 ×2.

The A1b board still lacked its USB/CC/VBUS/GND interface routing, right-edge passive moves and dangling-item cleanup. There is **no independent schematic or ERC** for the active board. It is retained only as a reference for the SAWAIZ 56 mm PCB layout, which must add the magnetometer/bridge/coil hardware and resolve the ADC1/pin and current-limit issues.

The two A0 antenna coupons remain DRC clean and are the first boards to order for bench coupons. The selected A16 60/64 CAD still needs a real PCB, the hub/backplane, harness/pogo connections, feed transitions, matching and reference distribution; none of those is in the current assembly.

## Model results

All HEX results below are **first-order analytical/scalar models**, not measured hardware and not full-wave FDTD. They rank ideas and set bench targets. The P0 validation is an archived solver cross-check; P2 is an archived full-wave antenna check, and A19 adds the isolated two-carrier openEMS tile patterns above. The synthetic tomography tests use their own Born/ray forward data; they are not cross-checks against measurement. The **A16 C5 16 × 1** row is the selected 328.05 mm desktop baseline; A19's 16 × 8 and 32 × 8 working-revision studies are above. The A12 16 × 1 row is the compact comparison, C3 64 × 1 is the retained scale-up, and A0/A1/A1b are historical comparisons.

### Array and point-spread function

Scalar phase-only model with all ordered TX/RX pairs, rows as listed. The 2.4 GHz rows use 81 tones over 2.400–2.480 GHz; the added C5 5.8 GHz figure uses 151 tones over 5.725–5.875 GHz. The same model predicts the saved P0 fixed-ring result (136.9 / 32.5 mm predicted vs 136.4 / 32.9 mm saved, vertical / horizontal).

| Array | Horizontal FWHM | Vertical FWHM | Array size | Ring diameter | Equal two-target split (V / H) |
|---|---:|---:|---:|---:|---:|
| **SAWAIZ C5 A16, 16 × 1** | **33.1 mm (2.4 GHz); 13.9 mm (5.8 GHz)** | **—** | **16** | **328.05 mm** | **— / 56 mm (2.4); — / 24 mm (5.8)** |
| SAWAIZ C5 A12 compact, 16 × 1 | 33.1 mm (2.4 GHz); 13.9 mm (5.8 GHz) | — | 16 | 307.55 mm | — / 56 mm (2.4); — / 24 mm (5.8) |
| SAWAIZ C3 scale-up, 64 × 1 | 32.1 mm (2.4 GHz) | — | 64 | 1,221.3 mm | — / 54 mm |
| P0 fixed ring, 32 boards, 4 rows | 32.9 mm | 136.4 mm | 128 patches / 256 ports | 800 mm | — |
| P0 translated ring, 31 poses | 35.4 mm | 40.3 mm | 128 patches / 256 ports | 800 mm | 72 / 60 mm |
| A0 HEX, 64 × 23 | 35.8 mm | 49.4 mm | 1,472 | 1,221.3 mm | 82 / 60 mm |
| A1 HEX, 52 mm, 48 × 25 | 38.9 mm | 39.5 mm | 1,200 | 793.4 mm | — |
| **A1b HEX, 60 mm, 48 × 23** | **38.1 mm** | **41.3 mm** | **1,104** | **915.4 mm** | **68 / 64 mm** |

A single ring has **no elevation resolution**. The selected A16 C5 desktop is a 16-node, 328.05 mm-diameter single ring; the A12 56/60 compact ring is 307.55 mm. The 2.4 GHz and 5.8 GHz scalar horizontal PSFs are 33.1 mm and 13.9 mm for both. The 5.8 GHz figure is a band-limited scalar model, not a two-target or full-wave result. For the previous 64-node, 1.22 m diameter C3 ring, 23 rings would give 49.4 mm vertical FWHM; 33 rings (2,112 nodes) is the first scalar option that brings both axes under 40 mm. That stack is deferred. A1b's 23 rows gave a vertical PSF close to the 51.96 mm row pitch; the P0 translated ring still wins vertically because it mechanically translates through sub-row positions. A1b's vertical split of 68 mm met the ~72 mm P0 two-target benchmark; the horizontal split was 64 mm vs 60 mm.

Simultaneous coherent control gives transmit/receive array gain, multiple beams and motion robustness, but it does **not** improve these diffraction-limited FWHMs. The table is the ideal coherent limit. The [full trade table](results/hex/trade.csv) and [A1 note](docs/hex64/A1.md) show the cost/size trade-off; [A1b's PSF is in summary.json](results/hex/summary.json). In the CSV, `array_height_mm` is rows × row pitch; the physical housing envelope is larger.

### Cavity, stacked patches, polarization and bandwidth

- Hex fundamental mode: `k·W = 3.4621` across flats, equal-area `k·a_eq = 1.8177`, calibrated by 0.9946 to the P2 disk. The 31.1 mm hex patch is predicted at **2479 MHz**; 34 mm → 2272 MHz and 39 mm → 1986 MHz, so the old 34/39 mm handoff was badly detuned.
- Two-pole stack model (ideal Q = 30, R = 50 Ω, capacitive coupling from the parallel plate estimate):

| Wd / Wp / gap | Coupling | Worst S11, 2.400–2.480 GHz | Tones ≤ −10 dB |
|---|---:|---:|---:|
| 34 / 39 / 5 mm (old handoff) | 1.77 pF | −0.39 dB | 0% |
| **31.1 / 31.1 / 6 mm (A1b)** | **1.24 pF** | **−10.17 dB** | **100%** |
| 30.8 / 30.8 / 5 mm | 1.45 pF | −8.25 dB | 32% |
| 31.2 / 31.2 / 8 mm | 0.93 pF | −9.18 dB | 95% |
| 31.1 / 32.5 / 3 mm | 2.47 pF | −6.31 dB | 57% |

- One Q = 30 mode gives about 54–59 MHz at −10 dB; the optimised two-pole stack gives about 92 MHz. Covering 2.300–2.600 GHz (300 MHz) would need an effective Q of about 5.4 or three-plus resonances. **Keep 2.400–2.480 GHz as the primary band.** The model omits the passive 1.6 mm FR4 loading, finite dielectric thickness, the feed and the exact gap field; full-wave and bench validation remain.
- The six-probe A0 matrix has **rank 2**, singular values 1.732 / 1.732, condition number 1.0: six feeds are two polarization modes, not six polarizations. At radius 8 mm, `J1(kr) = 0.403` vs `0.582` at the edge, about **48%** of edge-mode power, a reasonable 50 Ω feed region. The two slant probes are the A1/A1b implementation of that two-mode feed.

### USB Full-Speed and raw-IQ budget

At 80 MSa/s with ESP-SDR's 32-bit IQ word, 100 ms is **32 MB = 256 Mbit**:

| IQ format | 100 ms at 80 MSa/s | Time at 12 Mbit/s, best case | Fits in a 900 ms slot? |
|---|---:|---:|---:|
| 32-bit (ESP-SDR) | 32 MB | 21.3 s | **No** — 900 ms carries 10.8 Mbit = 1.35 MB |
| 20-bit (10 I + 10 Q) | 20 MB | 13.3 s | No |
| 16-bit (8 I + 8 Q) | 16 MB | 10.7 s | No |

The ESP32-C3 has roughly 400 KB SRAM, so it cannot buffer 32 MB; 1,104 nodes × 32 MB would be 35.3 GB per 100 ms frame. USB Full-Speed 12 Mbit/s is the signalling rate, not guaranteed bulk throughput. The practical path is **CSI/stepped-tone phase data** (small), on-node FFT/compression, or decimated IQ on an S3/S31-class part. A 100 ms decimated capture at 250 kSa/s × 32 bits is about 100 kB and transfers in ~0.07 s at 12 Mbit/s. A 10-minute slot makes the transfer of 32 MB possible (~21 s) but does not solve capture memory or the array-wide data volume.

For **normal USB-C** operation, D+/D− carry this digital data and control. For a private coherent reference, use a dedicated hub/backplane clock/REF distribution; SBU/SuperSpeed conductors are not guaranteed in ordinary USB-C cables and are unsafe to assume. The module must work as a normal USB 2.0 device and report whether coherent reference is present.

### Power, battery option and sensors

- **SAWAIZ magnetic load (concept):** every A16 node has an MMC5983MA, a three-turn TX coil and a five-turn RX loop plus an H-bridge; the old A12 also had a one-turn loop. At 100 mA per coil, the 16-node C5 desktop would draw **1.6 A / 8 W at 5 V**; the C3 64-node scale-up would draw 6.4 A / 32 W and a full 1,472-node stack 147 A / 736 W, if driven continuously. Staged/grouped excitation is mandatory in any larger build. The 100 mA level is an example, not a designed current limit.
- **Pin/ADC gate:** the current A1b draft uses GPIO0/1 for the RF-switch control and GPIO2 for strapping. Only GPIO3/4 (ADC1 channels 3/4) are free ADC1 channels; GPIO5/ADC2 is not reliable with Wi-Fi. The magnetometer needs I²C, the bridge needs control pins, and pickup loops plus a TX-current shunt need ADC1. A new pin map and current-limit/shunt/gain design are required. See [A11](docs/hex64/A11-sawaiz-prototype.md).
- ESP32-C3 TX peak is about **335 mA at 3.3 V (~1.1 W)**, RX about **80 mA (~0.26 W)**. The historical 48-node A1b ring is roughly **12.7 W all RX**, **13.5 W with one TX and 47 RX**, and **53 W peak all TX**, before converter losses. A 48-node 1S2P 18650 pack (~22 Wh) would run ~1.5 h at 13 W or ~25 min at 53 W ideally; 25 rings at full TX would be tens of kW. Use USB/AC or staged operation for full coherent TX and short bursts for battery work.
- **Base recommendation: USB/backplane power at the ring hub, no battery per node.** A per-node pouch/JST/charger/protection adds dollars and many failure modes; an 18650 holder does not fit a 52 mm module and is better on the hub. Optional hub battery: **JST PH 2-pin** (C295747) + a 1S LiPo pouch + **TP4056** 1S charger (C382139) + a properly sized 5 V regulator. The **MT3608 (C84817) is only ~2 A** and is not sufficient for a 48-node ring at peak. The phase reference/clock must still be distributed.
- **QMA6100P** 3-axis accelerometer (LCSC C2887190, ~$0.27 @1k, ~20k stock) is a good optional IMU for tilt/vibration/orientation. It is not an absolute-position sensor; ring registration stays mechanical.
- A MEMS mic per 60 mm node has a half-wavelength at only **~2.9 kHz** (for 52 mm, ~3.3 kHz). It is useful for low-frequency audio-band work, not a 40 kHz sonar array: at 40 kHz the spacing is ~7λ. For audio-band beamforming use multiple mics per module or a denser acoustic tile. For 40 kHz, use piezo transducers (C242176, ~$1.22 @1k) and a much denser array; the C3 has no DAC, so drive a piezo via LEDC PWM/transistor. Candidate digital mics are ICS-43434 (I2S, C5656610, ~$2.82 @1k) and SPH0641LU4H-1 (PDM, ~$1.99).
- **OLED: hub-only.** One 0.91″ I2C OLED (HS91L02W2C01, C5248081, ~$1.41–1.66) can show ring/node status, reference lock, slot/link, temperature and power. One thousand per-node displays would cost ~$1.5k–2k, draw tens of amps if lit, add fragile glass/windows and I2C pins, and are not useful on inward-facing modules. Add an optional 4-pin I2C header on the hub; keep per-module displays DNP.

### LCSC/JLC part snapshot

Approximate prices and stock at the time of research; verify before ordering. Full notes: [A3](docs/hex64/A3-power-acoustic.md), [A4](docs/hex64/A4-usb-c.md), [A1](docs/hex64/A1.md), [manufacturing review](docs/manufacturing/review.md).

| Function | Part / LCSC | Approx. price | Notes |
|---|---|---:|---|
| MCU | ESP32-C3FH4 / C2858491 | $1.38–1.71 | ~22k stock; native USB FS |
| MCU (A16 selected) | ESP32-C5HR8-V1.2 / C54951940 | $2.66–2.96 | QFN48; 8 MB PSRAM; no flash; 21 usable GPIOs; needs external QIO flash |
| External flash (A16 selected) | GD25Q128ESIG, 16 MB QIO | $1.37–1.52 | 3.3 V SOP-8; +$0.10/node decoupling; 8/16/32 MB options in A16 |
| Historical A12 MCU | ESP32-C5HF4-V1.2 / C54951939 | $3.02–3.36 | LGA48; 4 MB in-package flash, no PSRAM; 22 usable GPIOs |
| RF switch (A16 selected) | BGS12WN6 (two per node) | ~$0.19–0.46 each | 0.05–9 GHz SPDT, H/V only, **no CAL throw**; external calibration provision unresolved |
| Historical A12 RF switch | BGS13SN8E6327 / C3312946 | ~$0.26–0.36 | 0.1–6 GHz SP3T with CAL; stock was low; not in the selected A16 CAD |
| Magnetometer | MMC5983MA (LCSC C404329) | $1.56 in the SAWAIZ snapshot | New concept: 3-axis, ±8 gauss, I²C/SPI, 3 × 3 mm; not yet in a board |
| H-bridge candidate | TC118S | $0.058 in the SAWAIZ snapshot | 1.8 A continuous / 2.5 A peak, 1.6 Ω, SOP-8; external current limit needed |
| H-bridge alternative | DRV8837CDSGR / C191000 | ~$0.13–0.20 at small quantities | 1.8 A, 280 mΩ, 2 × 2 mm WSON, OCP/UVLO/TSD; costs more |
| 3.3 V LDO | AP2112K-3.3 / C51118 | ~$0.09–0.13 | ~50k stock |
| USB-C receptacle | C5184243 | ~$0.68–0.77 | ~2,835 stock; per-module in A1b, hub/backplane alternative open |
| 40 MHz crystal | Y1 3225 (part not yet selected) | — | Local fallback; confirm CL and load caps |
| IMU | QMA6100P / C2887190 | ~$0.27 @1k | Optional; ~20k stock |
| I2S MEMS mic | ICS-43434 / C5656610 | ~$2.82 @1k | Optional; verify stock; low-frequency use |
| PDM MEMS mic | SPH0641LU4H-1 | ~$1.99 | Optional; JLC stock ~1,076 |
| 40 kHz piezo pair | C242176 | ~$1.22 @1k | Separate dense ultrasonic front end |
| JST PH 2-pin | S2B-PH-SM4-TB / C295747 | ~$0.13–0.19 | Optional hub battery |
| 1S charger | TP4056 / C382139 | ~$0.07–0.10 | Optional hub 1S; not 2S |
| 5 V boost | MT3608 / C84817 | ~$0.04–0.05 | 2 A max; insufficient for full ring peak |
| 18650 holder | C2988620 | ~$1.25–1.43 | Hub option only if using 18650 |
| Hub OLED | HS91L02W2C01 / C5248081 | ~$1.41–1.66 | 0.91″ 128×32 I2C; hub only |
| 6-axis IMU alternative | QMI8658A / C3021082 | ~$1.01 @1k | Only if gyro orientation is needed |

### Coherence, hub and data plane

**Coherence is a system problem.** [ESPARGOS One](https://espargos.net/espargos-one/) demonstrates eight phase-synchronized ESP32s in a 4×2, dual-polarized 2.402–2.482 GHz array, with coherent 802.11 CSI, low-duty raw I/Q, and coherent TX/IQ beamforming/multiple beams. ESP-SDR supports ESP32-C3 and native USB; the 27 December update reports C5 raw receive I/Q up to 80 MS/s through an undocumented capture engine. But the ESPARGOS firmware is closed, coherent transmit firmware is not publicly released, and the array requires a reference signal distribution plus per-channel calibration. ESP-SDR is receive-focused and open-source. A local 40 MHz crystal is not a substitute for a shared reference.

The ring hub must provide:

1. **Reference/clock distribution** with controlled lengths to every module and a calibration path; chain REF/clock between stacked rings with the same discipline.
2. **Calibration and digital beamforming** software, per channel and frequency/mode; CSI calibration and I/Q TX waveform replay. Coherent TX requires your own implementation and authorization.
3. **Power, data and control**: a wired backplane/pogo link is preferred over using 1,104 radios as a Wi-Fi mesh. Time-sharing the same half-duplex radio between sensing and ordinary Wi-Fi data in scheduled slots is possible; raw-I/Q mode is separate firmware and resets PLL/AGC state, so treat a mode/channel change as a new calibration segment. Do not expect a 10-minute slot per node to give a useful 1,104-node frame time; aggregate at each ring hub and use only a few uplinks.
4. **A practical RF plan**: 1,104 nodes at full TX cannot share one 2.4 GHz channel as a data network. Use Ethernet/PoE or a wired ring bus for data/power, an optional separate gateway radio at the hub, and staged or licensed coherent transmission.

**Amateur licence:** coherent TX and beamforming experiments in the 2.4 GHz amateur band are possible subject to your national band, EIRP, duty-cycle, callsign/content rules and equipment authorization; this is not legal advice. Verify limits and get any required authorization before transmitting. The phase reference/clock distribution remains mandatory; a licensed radio does not remove it. See [A2](docs/hex64/A2-coherent.md) and [A4](docs/hex64/A4-usb-c.md).

## Synthetic test pattern and reconstruction

> **Geometry note:** this is the historical **A1b 48-node layer** (the full 48 × 23 ring was 1,104 nodes; this test used one layer). It is not the SAWAIZ 64-node one-ring prototype. The Born results remain a valid test of the 48-node layer only.

The first end-to-end synthetic imaging test used the chosen **one A1b layer**: 48 nodes on a 457.7 mm module-centre ring, 2.400–2.480 GHz in 1 MHz steps (81 tones), and **all 48 × 47 = 2,256 ordered TX/RX pairs**. It generated and saved the empty reference and loaded field for every pair and tone: **182,736 complex samples** per ideal or noisy dataset.

The test target is a seeded irregular multi-lobe phantom inside the central 400 mm diameter. Its density varies smoothly and contains three denser inclusions and one rarefied inclusion. Density spans 0.03–0.89, corresponding to a peak relative-permittivity contrast of 13.4 % at `alpha = 0.15` per unit density. A 2.5 mm truth grid (20,108 pixels) generates the data; the inverse uses a 5 mm grid (5,024 unknowns), so it is not solving the identical fine-grid inverse problem. The forward and inverse are 2-D scalar Born models with exact line-source Green functions.

![Seeded A1b one-layer test phantom and 48-node ring](results/tomography/a1b_2d/phantom_geometry.png)

### Reconstruction results

Born + isotropic-TV reconstruction used density bounds [0, 1], TV smoothing `delta = 0.02`, and `lambda = 1e-6` for both cases. The noisy dataset adds complex noise on the scattered field at 20 dB SNR plus static per-port amplitude/phase calibration errors of 0.5 % / 0.5° on the empty and loaded fields. The 14-iteration L-BFGS-B solutions recovered the irregular shape, the multi-lobe outline and all four inclusions:

| Metric (200 mm evaluation disk) | Ideal reconstruction | Noisy reconstruction |
|---|---:|---:|
| NRMSE | **10.31 %** | **10.31 %** |
| Pearson correlation | **0.9892** | **0.9891** |
| Support IoU (x > 0.05) | **0.9334** | **0.9334** |
| Support IoU (x > 0.10) | 0.9544 | 0.9534 |
| Reconstructed peak (truth 0.890) | 0.854 | 0.852 |
| Mass relative error | +0.113 % | +0.092 % |
| Relative data residual | 0.499 % | 10.055 % |

![A1b ideal and noisy Born + TV reconstructions, truth and error maps](results/tomography/a1b_2d/reconstruction_comparison.png)

The ideal and noisy reconstructions are almost identical at this high channel count and 20 dB scattered-field SNR. The remaining ~10 % error is dominated by the 5 mm inverse grid versus 2.5 mm truth, TV smoothing and sub-grid detail, not by the particular noise draw. The noisy inversion's data residual (10.06 %) sits at the noise floor; the ideal residual (0.50 %) comes from the coarse/fine mismatch plus TV. The recovered density is slightly blurred at the object edge and slightly low at the densest inclusion. See the [line profiles](results/tomography/a1b_2d/profiles.png) and [channel-data figure](results/tomography/a1b_2d/channel_data.png).

This test is **2-D and linearised Born**, with no multiple scattering, housing, mutual coupling, multipath or full-wave validation; it is a testbed for the data pipeline and inverse, not a prediction of measured image quality. The full setup, assumptions, data dictionary and limits are in [A5](docs/hex64/A5-synthetic-testpattern.md).

![All ordered TX/RX channel data, ideal and noisy, at 2.440 GHz and example frequency responses](results/tomography/a1b_2d/channel_data.png)

**Collected data:** [measurements.npz](results/tomography/a1b_2d/measurements.npz) (empty/loaded/scattered, ideal/noisy, shape `(81, 48, 48)`, axes `[frequency, TX, RX]`), [channels.csv](results/tomography/a1b_2d/channels.csv) (all 2,256 ordered pairs), [frequencies.csv](results/tomography/a1b_2d/frequencies.csv), [phantom.npz](results/tomography/a1b_2d/phantom.npz), [reconstruction.npz](results/tomography/a1b_2d/reconstruction.npz), and [summary.json](results/tomography/a1b_2d/summary.json). The generator/reconstructor is the [tomography package](tomography).

## Torso slice with tissue dielectric properties

> **Geometry note:** the torso test also uses the historical **A1b 48-node layer**, not the SAWAIZ 64-node ring. It is a linearised Born test, not a full-wave or physical measurement.

The next synthetic target is an **anatomy-like torso slice with published tissue dielectric values**. It is a 320 mm × 220 mm stylised chest/upper-abdomen section with skin, fat, muscle, lungs, heart muscle, blood, ribs, a vertebral body and a sternum. It is a geometric body model, **not a segmented patient CT**.

The relative permittivity and effective conductivity at 2.44 GHz come from the [IT'IS Foundation Tissue Properties Database](https://itis.swiss/virtual-population/tissue-properties/database/dielectric-properties/) (Gabriel dispersion model): skin 38.018 / 1.459 S m⁻¹, fat 10.824 / 0.267, muscle 52.742 / 1.732, lung 20.484 / 0.801, heart muscle 54.835 / 2.248, blood 58.280 / 2.536, cortical bone 11.387 / 0.392 and cancellous bone 18.560 / 0.802. The complex contrast is `χ = (εr − 1) + iσ_eff/(ωε0)`; values are held at their 2.44 GHz values over the 81-tone band.

![Stylised torso slice, tissue compartments and dielectric maps](results/tomography/a1b_body_2d/body_phantom.png)

### Empty-reference nulling and eight captures

The acquisition uses eight paired empty/loaded captures at all 81 tones and all 2,256 ordered TX/RX pairs. Each capture has independent receiver noise at 20 dB scattered-field SNR, a static 0.5 % / 0.5° per-port calibration error, and a common per-capture amplitude/phase drift of 2 % / 2°. The empty captures are used to subtract the direct field and to estimate receiver noise; the repeated captures are coherently averaged for denoising. The estimated empty-based noise is 0.1700 versus the true per-capture sigma 0.1716.

| Processing | Error vs noiseless scattered field |
|---|---:|
| Single capture, own-empty nulled | 14.69 % |
| Two-capture average | 10.45 % |
| Four-capture average | 7.44 % |
| **Eight-capture average, empty-nulled** | **5.34 %** |
| Eight-capture relative drift correction (tested, not selected) | 5.35 % |
| Noiseless reference | 0.00 % |

Relative per-capture drift correction (fitting each empty to the mean empty) did not improve over coherent averaging at eight captures, so plain mean-empty subtraction plus averaging is reported. A single matching empty alone adds a second noise draw: for this high-contrast body the scattered RMS is 1.716, much larger than the empty direct coupling 0.047, so the single-capture nulled data error (14.69 %) is higher than the raw loaded error (11.10 %, which still contains the direct term and is not a scattering-only dataset).

![Multi-capture denoising: data error and reconstruction NRMSE](results/tomography/a1b_body_2d/multicapture_denoising.png)

### Reconstruction and resolution limit

The inverse reconstructs two real maps, `Δεr` and `σ`, with the same complex-contrast Born model on a 5 mm grid, joint TV between the two contrast channels (`λ = 1e-5`, `δ = 0.02`) and L-BFGS-B for 200 iterations. The forward data are generated on a 2.5 mm grid.

![Torso reconstructions from single, eight-capture and noiseless data](results/tomography/a1b_body_2d/reconstruction_comparison.png)

| Case | Raw εr NRMSE | Raw σ NRMSE | 30 mm-block εr NRMSE | 30 mm-block σ NRMSE |
|---|---:|---:|---:|---:|
| Single capture, empty-nulled | 42.01 % | 47.73 % | 10.04 % | 14.45 % |
| **Eight captures, empty-nulled** | **39.49 %** | **41.69 %** | **8.76 %** | **11.23 %** |
| Noiseless reference | 39.19 % | 40.15 % | 8.34 % | 9.63 % |

![30 mm resolution-matched torso comparison](results/tomography/a1b_body_2d/resolution_matched.png)

The torso support is recovered (IoU 0.912 at εr > 2), with the high-permittivity heart/mediastinum and smoothed lung regions visible, but skin, fat, ribs and organ boundaries are below the resolution of one 48-node layer. Even noiseless data leave ~39–40 % raw 5 mm error; the 32.2 mm FWHM single-layer PSF sets the limit. At 30 mm resolution the eight-capture reconstruction is within 0.4 percentage points of the noiseless εr error and 1.6 points for σ.

**Repeated captures improve denoising, not anti-aliasing.** Identical captures add no new spatial or frequency samples; they only reduce receiver noise. The ring pitch is 59.87 mm versus a free-space half-wavelength of 60.44–62.46 mm, and the 1 MHz tone step has a 149.9 m unambiguous range, so the outside field is not range- or ring-aliased at this geometry. The 32.2 mm single-layer PSF is the limiting resolution; more nodes/rows, mechanical scanning or higher bandwidth would be required to improve it.

**This remains a high-contrast linearised Born test.** Real tissue multiple scattering and attenuation are not included; the 13–57 permittivity contrast is far outside the weak-scattering regime. It is a data-processing and geometry stress test, not a clinical result. Full details, tissue table and limits are in [A6](docs/hex64/A6-body-slice.md).

**Collected torso data:** [measurements.npz](results/tomography/a1b_body_2d/measurements.npz) (8 empty + 8 loaded captures, shape `(8, 81, 48, 48)`, plus single/multi/drift-corrected nulled data), [body_phantom.npz](results/tomography/a1b_body_2d/body_phantom.npz), [reconstruction.npz](results/tomography/a1b_body_2d/reconstruction.npz), [summary.json](results/tomography/a1b_body_2d/summary.json), [tissue_properties_2440MHz.csv](results/tomography/a1b_body_2d/tissue_properties_2440MHz.csv), and [channels.csv](results/tomography/a1b_body_2d/channels.csv). The profile plot is [profiles.png](results/tomography/a1b_body_2d/profiles.png).

## Frequency sweep constraints

> **Geometry note:** the A9 frequency-plan comparison used the historical **A1b 48-node layer** and A5 phantom. The frequency/channel constraints apply to SAWAIZ, but the 48-node PSF/NRMSE numbers do not automatically transfer to 64 nodes.

The 81-tone, 1 MHz-spaced grid used above is a **synthetic ideal**, not a native ESPARGOS WiFi mode. The practical options are:

- **Native WiFi CSI:** 20 MHz HT20 (56 measured tones) or 40 MHz HT40 (114 tones) at a channel centre. ESPARGOS One uses channels 1–13 (centres 2.412–2.472 GHz); switching channel is a separate acquisition and requires re-calibration. A realistic coverage plan is four non-overlapping HT20 channels (1, 5, 9, 13) or three overlapping HT40 channels near 2.422/2.442/2.462 GHz.
- **ESP-SDR raw I/Q:** accepts arbitrary whole-MHz tuning, and the C3 vendor tests received from 1850 through 2650 MHz, so an 81 × 1 MHz stepped sweep is technically possible. It is low-duty, receive-only in the open path, and calibration must be repeated at each frequency; returning to an earlier frequency does not restore its previous RF phase.

So frequency sweeping is possible as a **series of calibrated frequency/channel acquisitions**, but not as a seamless phase-coherent 1 MHz sweep. Every step also needs the shared clock/reference from the hub; the local-crystal fallback cannot supply it. Closing the 80 MHz gap by adding subcarriers (312.5 kHz spacing) does not increase total bandwidth and therefore does not, by itself, improve diffraction-limited resolution.

The Born-only frequency-plan test is now complete on the weak A5 phantom ([A9](docs/hex64/A9-frequency-sweep-multitx.md)):

| Plan | Channel captures | Unique tones | Span | PSF FWHM | 20 dB noisy NRMSE | 48-node frame, 100–500 slots/s |
|---|---:|---:|---:|---:|---:|---:|
| Ideal 81 × 1 MHz | 1 (not native) | 81 | 80.0 MHz | 32.22 mm | 10.31 % | 7.8–38.9 s as raw-IQ steps |
| HT20 channel 7 only | 1 | 56 | 17.5 MHz | 32.19 mm | 10.35 % | 0.10–0.48 s |
| 4 × HT20 | 4 | 224 | 77.5 MHz | 32.19 mm | 9.93 % | 0.38–1.92 s |
| HT40 one channel | 1 | 114 | 36.25 MHz | 32.19 mm | 9.99 % | 0.10–0.48 s |
| 3 × HT40 | 3 | 242 (342 raw) | 76.25 MHz | 32.19 mm | 9.90 % | 0.29–1.44 s |

For this weak phantom, WiFi channelisation works: even one 20 MHz channel gives essentially the same reconstruction as the synthetic 81-tone ideal. The multi-channel plans recover a small noise/robustness gain (noisy NRMSE 9.9 % vs 10.35 %), but the PSF is unchanged at ~32.2 mm — extra tones do not add resolution at this fractional bandwidth. The ideal 81 × 1 MHz plan is also much slower if implemented as raw-IQ steps, so channel-wise captures are the practical choice. The comparison used noiseless plus 20 dB noisy data with per-port 0.5 % / 0.5° calibration errors.

![Frequency plans and WiFi channel coverage](results/tomography/a1b_frequency_plans/frequency_plans.png)

![A5 reconstructions from the ideal and WiFi-channelised plans](results/tomography/a1b_frequency_plans/reconstruction_comparison.png)

![Noiseless and noisy NRMSE for each frequency plan](results/tomography/a1b_frequency_plans/frequency_metrics.png)

Data: [frequency-plan measurements](results/tomography/a1b_frequency_plans) and [summary](results/tomography/a1b_frequency_plans/summary.json).

## Coherent multi-TX illumination

> **Geometry note:** the A9 multi-TX result is for the historical **A1b 48-node layer**, with an idealised separate RX aperture. It is not the C3 64-node or C5 desktop hardware and does not include the magnetic front end.

“Multiple channels at once” was tested as **simultaneous coherent transmit antennas on one bonded 40 MHz HT40 channel** (two bonded 20 MHz channels, 114 tones at 2.442 GHz centre). Each of 48 TX nodes gets a complex phase/amplitude weight; all TX fields interfere at the object and form the more complex incident patterns below. The 48 RX ports record the combined field.

![Incident fields for coherent multi-TX illumination](results/tomography/a1b_multitx/illumination_patterns.png)

This is an idealised full-duplex/bistatic test. The current one-ring A1b node is half-duplex with one radio; it cannot transmit and receive at once. A separate receive aperture, or a TDD split that records only cross-links per snapshot, is required. HT40 itself uses two bonded 20 MHz channels simultaneously; a single C3 RF chain still cannot generate different WiFi channel centres (1/5/9/13) at once.

| Illumination | Data count | Patterns | 5 mm NRMSE | Support IoU |
|---|---:|---:|---:|---:|
| Sequential 48 TX | 262,656 | 48 | 10.32 % | 0.933 |
| 8 angular harmonics | 43,776 | 8 | 20.06 % | 0.665 |
| 16 angular harmonics | 87,552 | 16 | 9.34 % | 0.945 |
| 48 harmonics (full rank) | 262,656 | 48 | 10.34 % | 0.933 |
| 8 random phases | 43,776 | 8 | 11.99 % | 0.916 |
| **16 random phases** | **87,552** | **16** | **10.02 %** | **0.936** |
| 24 random phases | 131,328 | 24 | 10.21 % | 0.934 |
| 16 phase-conjugate focuses | 87,552 | 16 | 10.68 % | 0.928 |

![Sequential and simultaneous multi-TX reconstructions](results/tomography/a1b_multitx/reconstruction_comparison.png)

The illumination fields show the expected interference: concentric all-in-phase fringes, an angular-momentum vortex, random speckle-like patterns and a focused spot. Eight low-order harmonics are not enough (20.1 % NRMSE), while eight random patterns — which contain high angular modes — already reach 12.0 %. **Sixteen simultaneous patterns need one-third of the sequential data and recover A5 at roughly the sequential quality**: random 16 gives 10.02 %, focus 16 gives 10.68 %, and harmonic 16 gives 9.34 %. The harmonic-16 case being slightly lower than the full baseline at this fixed TV weight is a regularization effect, not super-resolution. The full-rank 48-mode basis gives 10.34 %, essentially the sequential baseline. A separate RX aperture with 16 simultaneous pattern slots could reduce the 48-slot acquisition by ~3× (32–160 ms versus 96–480 ms at 100–500 slots/s), but that hardware path is not current A1b.

Complex multi-TX patterns are therefore useful for shaped illumination, coding and compressed acquisition; they do not create new k-space or exceed the ~32 mm PSF. This test is noiseless and uses the weak A5 phantom. Noise and high-contrast tissue remain to be tested. Data: [multi-TX outputs](results/tomography/a1b_multitx) and [summary](results/tomography/a1b_multitx/summary.json).

## Capture timing, motion and superresolution

> **Geometry note:** the tables below are the historical **48-node A1b layer / 1,104-node ring** budgets. The selected A16 C5 timing is the same 16-node C5 budget (0.032–0.16 s single-channel one-polarisation; four polarisations 0.128–0.64 s), derived in [A12](docs/hex64/A12-c5-desktop.md); the C3 64-node scale-up timing is in [A11](docs/hex64/A11-sawaiz-prototype.md). The motion physics is unchanged.

The current architecture is half-duplex per node, so a full channel matrix is a **rolling sequence of TX slots**: one node transmits while all other nodes receive the same packet and its 20/40 MHz OFDM tones simultaneously. That one-TX/all-RX packet is the only true global snapshot. A 48-node layer needs 48 such slots; the 1,104-node ring needs 1,104. A 1,104-node all-TX global shutter is not a current A1b capability. A separate bistatic TX/RX aperture could capture cross-links synchronously, but that is a different architecture and does not produce the within-TX/within-RX pairs.

Using an optimistic **100–500 TX slots/s** planning envelope (to be replaced by an ESPARGOS `speedtest` measurement), and ignoring TX-role switching and backhaul:

| Frame, one polarization | 48-node layer | 1,104-node ring |
|---|---:|---:|
| One channel (20/40 MHz) | 0.10–0.48 s → 2.1–10.4 Hz | 2.2–11 s → 0.091–0.45 Hz |
| 4 × HT20, ~80 MHz | 0.38–1.9 s → 0.52–2.6 Hz | 8.8–44 s → 0.023–0.11 Hz |
| 4 × HT20, both polarizations | 0.77–3.8 s → 0.26–1.3 Hz | 17.6–88 s → 0.011–0.057 Hz |

The full matrix at one HT40 channel is about 2.06 MB for the 48-node layer and 1.11 GB for 1,104 nodes at complex32, single polarization; backhaul and channel-switch time can dominate. The A1b hub is not designed yet.

For a 48-node multi-channel frame (0.4–1.9 s), the torso can move significantly within one frame; the full 1,104-node frame spans several breaths. Breathing of 5–10 mm gives roughly **0.5–1.0 rad** of two-way phase change at 2.44 GHz, so motion must be gated, segmented or motion-corrected. A 5 mm shift is only about 15 % of the 32 mm PSF, but its phase effect is large.

**Sub-pixel motion is not free super-resolution.** A rigid translation in the linearised Born model only adds a phase ramp to the object's spatial spectrum; it does not add k-space support beyond the 32 mm PSF. Multiple frames can help SNR, motion estimation, gating and motion-compensated averaging. Non-rigid motion could in principle be exploited with a 4D motion-resolved model, but unknown natural breathing/heart motion is more likely to create artifacts than beat the diffraction limit. Motion also does not remove *static* standing waves from the ring/room (use empty reference, calibration and frequency diversity); body-related standing waves get only partial decorrelation from mm-scale motion. The current Born torso model has no multiple scattering/standing waves, so their removal needs a later high-contrast full-wave or explicit multipath model. The detailed timing table, phase calculations and proposed Born motion test are in [A8](docs/hex64/A8-timing-motion.md).

## Earlier P0/P2/P3 work

These remain the historical and calibration foundation. The active HEX direction does not invalidate them; the P2 antenna is still the last full-wave-validated element.

### P2 square antenna prototype

The selected P2 prototype has **28.7 mm square patches, 7.6 mm orthogonal feed offsets and 68.8 mm pitch**. Both Chimera finalist runs finished. Across 2.400–2.480 GHz the square achieved **−7.01 dB worst S11** and **−11.17 dB mean reflected power**; the 33.3 mm disk on its finest grid achieved −4.99 dB worst S11 and −9.46 dB mean reflected power. Selection followed the requested worst-band objective.

![Completed finalist comparison](results/design/validation.png)

[Equation screening and bench procedure](docs/screening.md) · [Full comparison](results/design/validation.csv) · [Raw square result](study/square2/setup.json)

The square still has one grid and the 8-port board, mask loading and bench validation remain pending. The 68.8 mm pitch and 50 mm width are retained for the P2/P3 ring. The historical P0 imaging studies use 61.4 mm pitch.

### P0 imaging model

Moving the ring matters most for vertical detail. In the ideal sweep, translating through 600 mm narrowed the centre point response vertically from 136 mm to 40 mm. Accounting for geometric spreading and dipole polarization gave a more conservative 50 mm estimate. The two-target test asks a harder question than imaging one point.

| Experiment at the centre | Horizontal | Vertical |
|---|---:|---:|
| Fixed ring, 81 tones, point width at half power | 32.9 mm | 136.4 mm |
| Translated, 81 tones, point width at half power | 35.4 mm | 40.3 mm |
| Translated, 2.442 GHz, vector dipole point width | 34.1 mm | 50.2 mm |
| Translated, 81 tones, first passing separation of equal coherent points | 60 mm | 72 mm |

The last row requires a 3 dB valley below the weaker peak with both peak positions within 8 mm of the true points. This is a noiseless, perfectly calibrated in-air reference; it says little about penetration in lossy materials. For a first bench test use a 400 mm diameter by 400 mm tall central cylinder and compare repeated measurements against [axial](results/vector.csv) and [radial](results/radial.csv) predictions.

![P0 point profiles, two-target test, off-axis sensitivity and initial antenna trials](results/overview.png)

### Historical 32-node C3 prototype

The previous ring held 32 tangent boards at an 800 mm face diameter with four square patches per 50 × 250 mm PCB and eight feeds at 68.8 mm vertical pitch. One ESP32-C3FH4 per board selected one of the eight feeds through a SKY13418-485LF; the board had a centred rear USB-C through a side recess. Its four-layer stack used L3 as the patch return and kept L2 clear under the patches. This is superseded by the HEX A1b modular/annulus architecture but its KiCad boards, DRC reports and manufacturing review remain useful reference.

| File | Purpose |
|---|---|
| [C3 active KiCad board](cad/C3-active.kicad_pcb) and [project rules](cad/C3-active.kicad_pro) | Previous 32-node active board; open together to inspect routing, planes, pads and constraints |
| [Exposed copper board](cad/C3-exposed.kicad_pcb) · [Rules](cad/C3-exposed.kicad_pro) · [Render](cad/exposed.png) · [DRC](cad/exposed.txt) | Matched comparison with the masked board |
| [SolidCraft assembly](cad/RingLab.solidcraft) | Previous board arrangement and rail geometry |
| [Front](cad/front.png) · [Rear](cad/rear.png) · [Pin map](cad/connections.csv) | Component placement and connectivity |
| [DRC report](cad/refill.txt) | Geometric and connectivity checks on the assigned board nets |
| [Geometry parameters](cad/parameters.json) | Disk and probe dimensions used by the board generator and drawing |
| [P0 snapshot](https://github.com/sawaiz/radarTomography/tree/ringlab-p0) | Original active layout, model and first full-wave trials |

![Previous 32-node ring with inward-facing patches, two rails and rear electronics](cad/RingLab.png)

The previous board has no independent schematic or ERC; KiCad DRC cannot check design intent. Verify RF launches, inactive switch loads, ground continuity, USB impedance and ESD, power integrity, crystal layout, thermal pads, via treatment, pin orientation and cable fit before ordering. The SolidCraft parts are simplified envelopes; fasteners, strain relief and the translation stage still need mechanical design. Keep the common 3.3 V supply: the ESP32-C3 minimum is 3.0 V, and the SKY13418's control input needs a level shift (the old 10 kΩ / 15 kΩ dividers target ~1.98 V). Check timing and noise margins on the bench. A1b's BGS13SN8 replaces that switch.

### What the P0 data processing does

1. Excite one port and exclude receive choices on the transmitting radio. The P0 ring has 63,488 ordered channels per frequency, or 31,744 reciprocal pairs with identical linear terminations.
2. Sweep 2.400–2.480 GHz in 1 MHz steps in simulation. The 81 tones, 31 translations and all directions give 159,418,368 complex samples. Scan profiles accumulate all contributions without storing a dense 31-pose signal cube.
3. Subtract the empty field from the loaded field after complex calibration. Apply conjugate propagation phases from transmitter to test point and back to receiver; sum coherently and plot squared magnitude. [Model assumptions and equations](docs/history/P0.md) describe the two-bead phantom and array indexing.
4. Test for phase drift, false peaks, motion sensitivity and clipping. The modelled bead signal is about 67 dB below the RMS direct field. Try a stronger reflector before attempting the dielectric phantom.

![Transmitted, received and background-subtracted simulated voltage](results/signals.png)

**Can frequency scanning help?** Yes, if phase survives switching and tuning. The [sweep and beat experiment](docs/interferometry.md) shows why a pilot is important and how path precision differs from target separation. [ESP-SDR](https://github.com/ESPARGOS/esp-sdr) documents receive capture. The coherent source and phase reference still need bench validation; a sample rate alone does not demonstrate a coherent sweep.

## Reproduce the results

Use Python 3.11 or newer. These commands restore the earlier channel archives without needing a field solver, verify them, regenerate the P0/interferometry/screening reports, and run the HEX analytical models:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python channels.py restore
python checks.py
python checks_ringlab_update.py
python checks_c3_iq_align.py
python interferometry.py
python report.py
python screen.py
python shortlist.py
python hex_analysis.py
python cad/check.py
python drawings.py
```

On Windows use the virtual environment's `python.exe`. The [test guide](docs/tests/README.md) covers regeneration, the openEMS campaigns, KiCad checks and what counts as a pass. Numerical studies were run on Chimera. Machine-specific connection details are unnecessary to reproduce the scripts.

Rebuild the historical A1b 3D files with the project venv:

```sh
.venv/bin/python cad/hex_a1b_solidcraft.py detail
.venv/bin/python cad/hex_a1b_solidcraft.py 12 11
```

Build the A16 CAD (committed 328.05 mm baseline plus the A19 working revision) and run the checks:

```sh
.venv/bin/python cad/sawaiz_c5_60_desktop.py detail
.venv/bin/python cad/sawaiz_c5_60_desktop.py ring
.venv/bin/python cad/sawaiz_c5_60_desktop.py stack8
.venv/bin/python cad/sawaiz_c5_60_desktop.py stls
.venv/bin/python cad/sawaiz_c5_60_hr8_pcb.py
.venv/bin/python sawaiz_ideal_design.py
.venv/bin/python checks_sawaiz_ideal_design.py
.venv/bin/python checks_sawaiz_c5_60.py
.venv/bin/python sawaiz_60mm_study.py
.venv/bin/python checks_sawaiz_60mm_study.py
.venv/bin/python openems_validation_figures.py
```

The A16 analytical script `sawaiz_ideal_design.py` still evaluates the
committed single-ring 328.05 mm baseline. The `stack8`, `stls` and PCB commands
write the A19 working revision; the KiCad PCB generator needs the KiCad 10
installation and its CLI.

Build the historical A12 56/60 compact CAD/analytical checks:

```sh
.venv/bin/python cad/sawaiz_c5_desktop.py detail
.venv/bin/python cad/sawaiz_c5_desktop.py ring
.venv/bin/python sawaiz_c5_analysis.py
.venv/bin/python checks_sawaiz_c5.py
```

Build the previous C3 64-node scale-up CAD, analytical summary and checks:

```sh
.venv/bin/python cad/sawaiz_ring.py detail
.venv/bin/python cad/sawaiz_ring.py ring
.venv/bin/python sawaiz_analysis.py
.venv/bin/python checks_sawaiz.py
.venv/bin/python checks.py
```

Render the selected A16 60/64 views with Blender 5.x (about 25 s each on the local Apple M3 Metal GPU; Chimera is optional):

```sh
blender -b -P blender/sawaiz_c5_60_renders.py -- renders rear
blender -b -P blender/sawaiz_c5_60_renders.py -- renders front
blender -b -P blender/sawaiz_c5_60_renders.py -- renders carrier
blender -b -P blender/sawaiz_c5_60_renders.py -- renders ring
```

Render the 64 × 32 full-body concept and its labelled poster (about 60 s at
1600 × 2000, 64 Cycles samples, on the local M3 Metal GPU):

```sh
blender -b -P blender/sawaiz_fullbody_renders.py -- /tmp/sawaiz_fullbody_64x32_raw.png
.venv/bin/python blender/caption_fullbody.py /tmp/sawaiz_fullbody_64x32_raw.png renders/sawaiz_fullbody_64x32_concept.png
.venv/bin/python sawaiz_fullbody_estimate.py
.venv/bin/python checks_sawaiz_fullbody.py
```

The render is an illustrative geometry concept, not a reconstructed scan. It
uses 1600 × 2000 raw pixels; the captioner adds the title/disclaimer bands to
make the 1600 × 2624 poster.

Rebuild the A19 synthetic A16 studies and their figures (the full dependencies
are in [the array comparison](results/tomography/focus32/README.md) and [the
bone report](results/tomography/a16_bones/README.md); the isolated-tile
openEMS commands are in [the pattern report](results/a16_pattern/README.md)):

```sh
.venv/bin/python -m tomography.a16_arm
.venv/bin/python -m tomography.a16_bone_data
.venv/bin/python -m tomography.a16_bones
.venv/bin/python -m tomography.a16_multi_arm
.venv/bin/python -m tomography.a16_bone_report
.venv/bin/python -m tomography.a16_chirp
.venv/bin/python -m tomography.a16_sweep_report
.venv/bin/python -m tomography.focus_array
.venv/bin/python -m tomography.focus_wave
.venv/bin/python -m tomography.focus_chirp
.venv/bin/python -m tomography.focus_stress
.venv/bin/python -m tomography.focus_limits
.venv/bin/python -m tomography.focus_bandcheck
.venv/bin/python -m tomography.focus_torso
.venv/bin/python -m tomography.focus_thorax_wave
.venv/bin/python -m tomography.focus_report
.venv/bin/python -m tomography.focus_links --fresh --wave
.venv/bin/python -m tomography.focus_links_view
.venv/bin/python -m tomography.check_a16_arm
```

The isolated tile openEMS campaign needs Octave/openEMS and is launched as
described in the [pattern report](results/a16_pattern/README.md). The native
chest32 report is regenerated from the tracked one-transmitter archives:

```sh
.venv/bin/python em/torso32/report.py
.venv/bin/python em/torso32/check_native.py
```

The historic A12 views are rebuilt with `blender/sawaiz_c5_renders.py` and `renders` modes `rear`, `front`, `ring`.

Render the previous C3 scale-up views:

```sh
blender -b -P blender/sawaiz_renders.py -- renders rear
blender -b -P blender/sawaiz_renders.py -- renders front
blender -b -P blender/sawaiz_renders.py -- renders ring
```

The active-board DRC report is generated with KiCad 10:

```sh
kicad-cli pcb drc --refill-zones --exit-code-violations -o cad/hex-a1b-active.txt cad/HEX-A1b-active.kicad_pcb
```

Regenerate and validate the synthetic 2-D test (about 31 s on the local Mac):

```sh
.venv/bin/python -m tomography.run_a1b_2d --out results/tomography/a1b_2d
.venv/bin/python -m tomography.check
```

Regenerate and validate the torso eight-capture test (about 95–105 s on the local Mac):

```sh
.venv/bin/python -m tomography.run_a1b_body_2d --out results/tomography/a1b_body_2d
.venv/bin/python -m tomography.check_body
```

Regenerate and validate the Born channelized frequency-plan and coherent multi-TX tests (about 5–6 min):

```sh
.venv/bin/python -m tomography.run_a1b_frequency_plans --out results/tomography/a1b_frequency_plans
.venv/bin/python -m tomography.run_a1b_multitx --out results/tomography/a1b_multitx
.venv/bin/python -m tomography.check_frequency_plans
.venv/bin/python -m tomography.check_multitx
```

### Data and cleanup policy

The A19 work added about 682 MB of regenerable result data. Bulk arrays and
self-contained HTML viewers under `results/` are therefore ignored:
`/results/**/*.npz` and `/results/**/*.html`. The keep-list exceptions are the
three small native chest32 arrays, the three small A16 arm reconstruction
archives, and the native chest32 report. Source, READMEs, static PNG/SVG
figures, CSV/JSON tables, openEMS HDF5/XML/logs, CAD sources and printable STLs
are tracked. The older A1b/A5/A9 archives remain as previously committed; the
policy applies to the new generated bulk outputs. Local copies of the ignored
arrays/viewers remain in this working tree for analysis and can be rebuilt with
the commands above.

The working-tree cleanup removed stale `.bak`, `.DS_Store`, `.kicad_prl` and
`__pycache__` files outside the virtual environment. It did not delete the
large local simulation arrays. The validation entry points are:

```sh
.venv/bin/python checks.py
.venv/bin/python checks_sawaiz_c5_60.py
.venv/bin/python checks_sawaiz_fullbody.py
.venv/bin/python em/torso32/check_native.py
.venv/bin/python -m tomography.check_a16_arm
```

## What to build and validate next

1. **Complete the A16 C5 active board.** The working concept KiCad layout for the 60 mm board now places the C5HR8, 16 MB GD25Q128ESIG QIO flash, two BGS12WN6 SPDTs, MMC5983MA/I²C, H-bridge, USB-C and RF image plane. It has **34 DRC violations, 22 unconnected pads and no schematic/ERC**; finish the schematic and parity, RF feeds/matching, pickup-loop ADC1 inputs, current limit/shunt/gain, coil return, calibration provision (the SPDTs have no CAL throw) and 0.8 mm suspended 42/22 driven-ring carrier with its feed transitions. Confirm the HR8 GPIOs (21), QFN48 centre-pad footprint, flash decoupling and H8 pin mapping, then get a clean DRC/ERC. Do not order the historical C3 board or this concept layout.
2. **Explain and fix the 5.8 GHz off-axis lobe.** The new isolated two-carrier tile pattern peaks **48° off the inward axis** and is −10.5 dB at the bore axis. Re-run with the 13 mm patch feed, the 22 mm aperture, both rings, rim coils, housing and neighbours, check mesh convergence and measure the realisable match and pattern. Model and measure the patch on the active target face; the current openEMS patch check is probe-loaded and the new pattern omits key structures. Use 5.8 GHz 20/40 MHz WiFi channels; covering 5.18–5.885 GHz needs a broadband element.
3. **Run the C3 IQ timing bench first.** Build the optional [A18](docs/hex64/A18-c3-iq-alignment-firmware.md) `IQALIGN` firmware against the pinned C3 ESP-IDF, collect two-node common-pilot records with fixed gain, and verify the phase/clock estimate. Add a two-tone/chirp or shared trigger to resolve the absolute epoch. Only then move raw-I/Q and TX→RX→TX tests to the C5 bench. Establish the shared reference, calibration and a permitted TX method before claiming imaging.
4. **Bring up one node magnetically and electrically.** Measure sensor offset/noise with USB, Wi-Fi and bridge on; measure coil current, decay, heating and ground eddy-current pickup; compare direct field and target-induced change above drift; decide whether the amplifier is needed. The 0.56 nT vs 40 nT sensitivity case remains the go/no-go.
5. **Design the 16-node desktop hub.** It must supply the 5 V coil pulses (1.6 A / 8 W at 100 mA continuous), data, shared reference/clock and calibration, and decide whether USB-C stays on every module.
6. **Build and calibrate the one C5 ring — starting with the working two-ring stack.** Verify the driven/passive ring match, the 2.4 GHz 80 MHz bandwidth claim and the 5.8 GHz coupling/pattern before treating the stacked geometry as an improvement. The modelled ring separation is about 8.94 mm, not the ideal 8.1 mm estimate, and the stack has no bench data. Verify the scalar 33.1 mm / 13.9 mm horizontal PSF targets as model goals. The ring has no elevation resolution; do not present it as 3-D imaging. The 5.8 GHz scalar result is not a full-wave/two-target guarantee.
7. **Prove the data path on one ring**: on-node FFT/correlation and phase-aligned averaging, compressed versus raw phase/amplitude, timestamps/calibration/noise metadata, and actual USB/hub throughput. At 64 bins/4 B/10 scans/s the 16-node estimate is 1.2288 Mbit/s/node and 19.66 Mbit/s aggregate; it is not yet achieved.
8. **Only then stack rings or scale up.** A16's 16 × 8 synthetic stack is a model, and the 32 × 8 ring did not improve interior recovery; no 16 × 8 hardware exists. A19's 64 × 32 plan needs **2,048 nodes, 4,096 ports, a 1.37 m × 1.80 m envelope and about 1,245.5 h of cell-scaled low-band FDTD for the present H-only protocol**, so it is an architecture study, not a build target. A 16-node single ring has no vertical information. For the previous 64-node C3 scale-up, 33 rings (2,112 nodes) is the first scalar option under 40 mm both ways. Decide whether any scale-up moves to C5.
9. **Keep the magnetic modes separate:** static vector-field mapping, driven magnetic response and passive RF emission localisation are new experiments. Merge them into a multi-modal claim only after each is calibrated. The current Born microwave code does not model them.
10. **Keep the model evidence honest**: A19's 16 × 8/32 × 8 and 64 × 32 results use synthetic fields and isolated element patterns, not native multi-transmitter data. Before scaling, replace the provisional high-band pattern with a validated feed/housing/neighbour model, add measured phase/clock drift, mutual coupling and a motion model, and use full-wave EM for the high-contrast stack and shielding. Do not treat ray/Born scores as clinical capability or the 64 × 32 render as a scan.

The [original reference package](RingLab/README.md), [updated handoff](ringlab_export/README.md) and [historical purchasing estimates](ringlab_export/purchasing.md) are preserved for context. Earlier passive VNA boards and their fabrication previews are separate from the C3 and HEX designs.

[Electronics review and JLC parts costs](docs/manufacturing/review.md) · [Board construction cost comparison](docs/manufacturing/construction.md). The JLC/LCSC prices above are a stock/price snapshot, not a quote; verify before ordering.
