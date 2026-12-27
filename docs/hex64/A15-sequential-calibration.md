# Calibrated sequential transmission baseline

The user selected sequential transmission with a retained reference interface. This supersedes simultaneous multi-TX as the first hardware milestone. The selected geometry remains the 16-node C5 desktop. One array node transmits per measurement slot. Other nodes receive the same burst, with bands and polarizations scheduled separately. Simultaneous coherent TX remains a future mode.

> **Switch-architecture conflict (A16, 27 December 2026).** The selected A16 60/64 concept implements the user's architecture of **two identical BGS12WN6 SPDTs**, one per band. Those switches have only H and V throws and **no CAL throw**, so they cannot meet the H/V/CAL requirement below by themselves. A separate calibration injector/coupler or a third switch is unresolved and is now a mandatory design gate. Do not release a board or treat the A15 calibration sequence as hardware-ready until that provision and its transfer function are defined. The sequential-TX calibration principles below remain the plan.

> **Raw-I/Q update (27 December 2026).** [A17](A17-ringlab-iq-software-backlog.md) records the RingLab report of C5 raw receive I/Q through an undocumented capture engine, bounded C5 transmit replay and an RX→TX→RX phase-kit that has passed host tests only. Raw I/Q makes direct phase measurement and software clock/IQ calibration possible, but does not establish phase continuity across a TX/RX turnaround, remove the need for the reference interface, or supply the missing CAL provision. The TX→RX→TX observer test is the go/no-go experiment. Until it produces a stable result, this sequential calibrated plan and its switches/epochs remain the baseline.

> **C3 bench priority (27 December 2026).** The first raw-I/Q firmware test now targets the ESP32-C3. [A18](A18-c3-iq-alignment-firmware.md) implements per-capture pilot phase and shared-reference clock estimation, with a host simulation and a common-pilot two-board experiment to run first. It does not add a C3 transmitter, a shared capture trigger or an absolute timing epoch. The C5 reference interface, windowed phase-per-burst requirement and sequential calibration principles below are unchanged.

## Reference interface retained in the design

Keep both BGS13SN8 SP3T switches, with H, V and CAL paths per band. Do not replace them with two-throw switches without an equivalent calibration path. CAL injection must have known transfer functions, attenuation and isolation. Specify safe RF levels from actual chip and switch limits before schematic release.

Reserve separate hub interfaces for a common clock, capture trigger/synchronization and RF calibration distribution. USB-C remains standard USB power/data. Local crystal fallback supports standalone operation but does not establish phase coherence. Connector type, clock electrical levels, reference frequency plan, distribution topology and PCB placement remain open design tasks. No connector is claimed to exist in the current concept CAD.

Provide a per-burst TX monitor using a known wired coupler/tap path to a reference receiver. It must observe the same burst as the scene receivers and share their calibrated phase/time reference. A reserved array node is an alternative only if its known reference path is stable and independent of the scene; reserving one reduces available imaging channels. The monitor hardware is additional to the 16-node imaging budget until selected.

Switching the sole receive chain to CAL prevents it measuring the scene at that instant. Therefore bracketed CAL captures cannot, by themselves, remove arbitrary phase jumps in every transmitted burst. Use the simultaneous monitor and verify residual receiver phase stability over each calibration interval. Receiver resets or untracked phase changes invalidate affected measurements.

## Calibration sequence

1. Warm up, fix radio gain and power, record firmware and hardware revisions, temperature, clock/reference source and geometry. Check clipping and noise with transmitters off.
2. For each band, channel, bandwidth, gain and switch state, measure the reference distribution. Characterize cable delays, amplitude and phase. CAL bypasses antenna branches, so also characterize H/V path differences and feed launches separately using a fixture or known calibration target.
3. Calibrate receive-chain relative phase, gain, timing and frequency offset with a common reference. Establish transmit-path correction for every node and feed. Preserve an explicit phase/delay origin; absolute phase has an arbitrary gauge.
4. Capture an empty scene with the same schedule and reference procedure as the target. For every burst, capture the monitor, align time/frequency and apply channel corrections. Normalize complex scene measurements by the characterized TX monitor response. Reject weak, clipped or missing monitor captures rather than dividing by them.
5. Capture the target scene. Correct both empty and loaded measurements into the same phase/amplitude reference before subtraction. Repeat reference captures at each retune or gain change and periodically within long acquisitions. Check drift between bracketing captures; interpolate only when measured drift supports it.
6. Revisit selected channels at the end of each scan. Repeat after resets and with a held-out known target. Record repeatability and reconstruction error, including mismatch between forward model and measurements.

A useful measurement model is y_rt = g_rx,r H_rt g_tx,t s + noise. The monitor observes m_t = g_monitor C_t g_tx,t s + noise. Their ratio cancels source variation only after accounting for the monitor gain and calibrated coupling C_t. A reference network with unknown drifting phase simply transfers that uncertainty into H.

## Schedule and records

For each selected band/channel, visit every transmitter, then both TX feeds and both RX feed states. All available receivers capture each burst. With one RF chain per node, four polarization combinations require four slots per transmitter. Sixteen nodes give 64 slots/channel, 960 ordered TX/RX/polarization coefficients per frequency bin, excluding self reception. A dedicated additional monitor preserves those counts.

Keep slot duration measured, including settling, reference captures, guards and transfer. At the earlier assumed 100–500 slots/s, four channels take 0.512–2.56 seconds before overhead. The 10 full scans/s example is not a promise for this schedule. Coefficients use explicit int16 I + int16 Q for four bytes per complex value, with scale and saturation flags. Retain occasional raw IQ/reference captures.

Each record includes scan/slot/burst IDs, TX/RX IDs, both feed states, frequency/channel/subcarrier, bandwidth, gain, TX power setting, reference ID, calibration version, timestamps, temperatures, complex coefficient, quantization scale, clipping and validity flags. Never merge across calibration epochs silently.

## Bring-up and acceptance

Start with one transmitter, two receivers and the reference monitor, using controlled paths. Measure phase/amplitude repeatability across retunes, resets and temperature. Add a second sequential transmitter and show that a known delay/displacement is recovered after switching transmitters. Then expand to the 16-node ring.

Set acceptance thresholds from a sensitivity sweep of reconstruction versus phase error, gain error, drift and missing channels. Log measured RMS and worst-case errors; do not adopt an arbitrary phase number as a proven imaging requirement. Use a held-out target and repeated scan to establish usable scan time before testing moving targets.

Future simultaneous TX needs deterministic phase-aligned waveform generation, TX-chain calibration, simultaneous monitoring and waveform separation or known coherent illumination weights. The retained reference interface supports that work but does not implement it. Compare future modes at equal total energy, acquisition time and noise.

Source for established calibration concepts https://espargos.net/docs/calibration.html
