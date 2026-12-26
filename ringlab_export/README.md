# RingLab — updated engineering handoff
26 December 2026

## Objective
Build an inexpensive multistatic 2.4 GHz microwave imaging instrument, characterize recoverable spatial and dielectric information using simulation and measured data, and scale from two radios to eight and eventually 32–128. Prefer reproducible measurements over visually impressive reconstructions.

## Current decisions (supersede earlier alternatives)
- ESP32-C3FH4, integrated 4 MB flash, independent 40 MHz crystal, native USB serial/JTAG. No Wi-Fi networking or BLE during measurements; RF reserved for experiments.
- Four identical dual-linear-polarized PCB patches per radio, eight selectable feeds, central SKY13418-485LF SP8T candidate. Symmetric vertical spacing initially 61.4 mm, patch diameter about 33 mm, board approximately 45–50 × 250 mm. All dimensions provisional pending openEMS.
- Four-layer FR4, continuous ground behind patches, rear-only assembly, central radio and switch. Use actual fabrication stackup; do not assume nominal dielectric spacing. Keep RF traces short and symmetric where practical, calibrate unequal lengths rather than meander.
- One USB-C per module, no onboard hub, no external RAM, no local motors, no optical or wired clock distribution. Software synchronization first. Global vertical translation only; ring diameter adjustable up to 1.2 m.
- RESET and BOOT tactile buttons, power/status/RF LEDs (static during captures), recovery and supply test pads, fiducials, mounting holes, revision markings, optional shield footprint and matching footprints.
- Central custom 32-port USB 2.0 hub with 2 m cables, PD power and host data. Dedicated PD input fallback because ordinary host ports may not source sufficient power. Individual port protection, no backfeed, verify host endpoint capacity. Eleven four-port hubs in three levels is one candidate. 100 W PD target; at 250 mA per module and 5 W hub overhead, about 49 W input at 92% conversion efficiency.
- Home assembly on NeoDen YY1; 0603 ordinary passives, 0402 RF parts, same button footprint, minimize feeder changes. Order common parts in reels, specialized ICs in 50–100 quantities. Verify panel dimensions against actual machine and reflow equipment.

## Measurement strategy
Raw IQ experiments using ESPARGOS esp-sdr (https://github.com/ESPARGOS/esp-sdr). C3 experimental capture supports finite bursts, not continuous full-bandwidth streaming; verify firmware capabilities and TX waveform availability. Start with raw captures over USB, later reduce to complex response, CFO, gain, noise, clipping, timestamps and calibration metadata. Use fixed gain where possible.

All radios take turns transmitting; fit pairwise frequency differences to a weighted graph model. Choose one master or ensemble reference. Reciprocal measurements and triangle closure can constrain phase under an ideal oscillator model, but independent TX/RX chain offsets and packet resets may violate it. Frequency alignment alone does not establish phase. Test two simultaneous carriers with small frequency offset; received power beat phase can cancel receiver LO phase, but requires common timing and calibration of propagation, TX phase and gain. Deterministic simultaneous transmission is unverified. Software cannot recover unobservable phase.

Two orthogonal feeds form a polarization basis; calibrated complex 2×2 channel matrices permit virtual arbitrary linear/elliptical polarization. More feeds on one patch do not necessarily add independent information. Four spatially distinct patches add vertical diversity. Same-radio port-to-port measurements are unavailable. Simultaneous coherent illumination can improve SNR or suppress background, but linear combinations do not create independent information beyond a fully measured linear channel matrix.

## Simulation
Sweep ring diameter 0.3–1.2 m, node counts 8–128, PCB width 40–60 mm, patch diameter 30–38 mm, pitch 45–80 mm, substrate and actual stackup, feed locations and matching, ground width and backing. Compare circular/square/crossed-slot designs. Model single patch, full eight-port board, two boards, eight boards and full ring. Include inactive switch termination, switch complex leakage, line loss, embedded vector patterns, mutual coupling, room reflections, temperature, CFO, packet phase, gain, noise and clipping. Compare reflective SP8T against higher-isolation absorptive alternatives if needed. Use analytic Green functions for broad sweeps, openEMS for EM validation, noise-whitened Jacobian singular values and Fisher information for optimization. Measure localization separately from two-object resolution. No full-wave simulation or experimental validation has been completed in this conversation.

## Scale and data
For N boards, eight ports each, directed interboard channels = 64 N(N−1). At 81 frequencies, complex float32 pairs require 8 bytes per channel per frequency. 32 boards: 63,488 channels, 41.14 MB per height. 64: 258,048 channels, 167.22 MB. 128: 1,040,384 channels, 674.17 MB. Global scan multiplies by number of heights. Frequency points are a proposed simulation/acquisition grid, not a demonstrated C3 tuning capability.

## Test gates
1. Two SuperMinis: USB raw IQ, fixed gain, CFO drift over 24 h, phase repeatability across TX/RX and retunes, known displacement, noise and clipping.
2. Eight SuperMinis: graph calibration, reciprocal/closure tests, simultaneous TX beat experiment, empty-ring background, known targets.
3. Eight custom boards: characterize all switch states, antenna patterns, leakage, USB noise, thermal drift, compare openEMS. Use steel sphere, rod, two spheres, water phantom, metal plate and dielectric target.
4. Scale to 32 only after establishing repeatable observables. If coherent phase fails, evaluate amplitude-only tomography and differential observables rather than claiming coherent imaging.

## Procurement and assembly
See purchasing.md. Prior prices are planning estimates, not a live cart or fabrication quotation. Build eight custom PCBs first, then order remaining bare boards after validation. Keep spare parts for feeder loading and rejected pickups.

## Main blockers
ESP32 raw TX and RF phase observability; repeatability of PLL/packet phase; actual analog IQ bandwidth and tuning; switch isolation and logic levels; actual stackup and antenna matching; receiver dynamic range; USB hub throughput and power; cable emissions; geometry and room multipath. No routed updated PCB, verified current BOM, or measured performance is supplied here.
