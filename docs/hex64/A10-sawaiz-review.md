# A10 — SAWAIZ review: magnetic sensing, geometry and data-path proposals

**Source:** [SAWAIZ engineering update, 27 December 2026](SAWAIZ-update-2026-12-27.md) and its [cost CSV](../manufacturing/sawaiz-estimated-costs-2026-12-27.csv). The supplied ZIP had SHA-256 `454abaf4feae258049354b053080d8b414feb2fe9bd9da8cf4500319fb0c734c`.

**Status: design review, not a new result.** The update explicitly records proposals and decisions without simulation output or bench measurements. This note compares each item with the repository as it stood at A9. No SAWAIZ CAD, firmware, EM solve, magnetic model or bench test was supplied or run here. The arithmetic checks below are simple geometry, field, data-rate and pin-budget calculations. They are not validation of the proposal.

> **Decision taken after this review (27 December 2026):** use the SAWAIZ 64-module, 60 mm-module size and the already-optimised two-feed patch stack; build **one 64-node ring first**; populate the **full magnetic front end** (MMC5983MA, pickup loops, three-turn coil and H-bridge) on every node in the concept CAD. Additional rings are deferred. The implemented baseline is recorded in [A11](A11-sawaiz-prototype.md). The feasibility gates below still stand.

> **Later same-day decision:** the selected desktop prototype moved to the **C5 16-node one-ring** with a dedicated 5.8 GHz patch; see [A12](A12-c5-desktop.md). The C3 64-node one-ring remains the scale-up. The review gates below still apply.

## Bottom line

The name and the wider RF + magnetic direction can be kept, but the update was **not a drop-in change to the then-current A1b baseline**. Its 64 modules per layer and approximately 1.22 m ring are the earlier **A0** geometry (64 × 23 = 1,472 nodes), whereas A1b was 48 × 23 = 1,104 nodes at 915.4 mm. The magnetometer itself is a capable part, but the proposal adds a pin/ADC conflict, substantial coil current and a marginal small-signal sensitivity case. Those need one-node tests before committing a ring, and certainly before committing 23 rows.

The subsequent decision was:

- use the 64-module, 60 mm-module geometry at approximately 1.22 m diameter;
- build **one ring first**, with the full magnetic front end on every node;
- keep the already-optimised two-feed RF patch stack;
- defer additional rings; a 33-ring, 2,112-node stack is the first scalar candidate that reaches 40 mm vertically.

The review's remaining electrical, magnetic, BOM and test gates are unchanged.

## 1. Name, acronym and logo

**Supplied:** SAWAIZ = *Synthetic Aperture Waveform Array Interferometry for Zonal Imaging*; the logo concept is a staggered blue hexagonal cylinder with intersecting wavefronts and a highlighted Z. The update says the name and concept were chosen.

**Assessment:** the name is useful as the umbrella for the combined RF and magnetic programme, but it does not by itself change any measured or modelled capability. The magazine-style logo artwork was **not in the ZIP**; only its description was supplied. No image or vector file was added for it.

## 2. Geometry, layer count and housing

### 2.1 The 64-node geometry is A0, not A1b

| Property | Current A1b | SAWAIZ update | Consequence |
|---|---:|---:|---|
| Finished module across flats | 60 mm | 60 mm | unchanged |
| Modules per layer | 48 | **64** | new geometry/cost/PSF |
| Module-centre ring diameter | 915.4 mm | **~1,221.3 mm** | A0 diameter; 1.33× A1b |
| Row pitch / alternate-row offset | 51.9615 mm / half a pitch | 51.96 mm / 2.8125° | same |
| Rows | 23 | **not stated** | must be frozen |
| Total nodes if 23 rows | 1,104 | **1,472** | A0 node count; +33 % |

The source's 64 modules at 60 mm and approximately 1.22 m diameter reproduce the A0 ring in the existing model. If 23 rows are retained, the array is 64 × 23 = 1,472 nodes. The update does not state the row count, target volume or whether the 64-node layer is for a one-ring prototype or the full cylinder.

The existing scalar models give:

| Array | Horizontal FWHM | Vertical FWHM | Equal two-target split, V / H |
|---|---:|---:|---:|
| A0 HEX, 64 × 23 | 35.8 mm | 49.4 mm | 82 / 60 mm |
| A1b HEX, 48 × 23 | 38.1 mm | 41.3 mm | 68 / 64 mm |

So moving to 64 nodes at 1.22 m with 23 rows would improve the horizontal figure slightly but **make the vertical FWHM and vertical two-target separation worse**. A1's trade study found that a ~1.2 m ring needs roughly 31–35 rows to approach 40 mm vertical resolution without translation, i.e. about 1,984–2,240 nodes at 64 per row. That is much larger than the 1,472-node reading of the update and multiplies magnetometer cost and coil power.

All A5–A9 timing, PSF, Born, torso, frequency-plan and multi-TX results were computed for the 48-node A1b layer. They do not transfer automatically to the SAWAIZ 64-node geometry.

### 2.2 Housing

**Supplied:** two interlocking PETG halves with printed registration and snap joints; no magnets, metal fasteners or radome; keep a universal front spacer and curvature-specific rear.

**Assessment:** removing magnets is helpful for a magnetometer: a permanent magnet next to a 3-axis sensor would dominate or saturate it. The current A1b CAD does not use magnets in its module assembly, so this is compatible with the current direction. But the PETG snap housing, the universal front spacer and the curvature-specific rear are **not in the supplied files** and are not the simple A1b envelopes. They need real tolerance, creep, repeated-open/close and serviceability checks before they become the baseline. "No radome" makes the stack accessible for a bench, but leaves the patch and coils exposed to handling and possible later environmental protection; if a radome is added later it must also be checked for RF and magnetic compatibility.

Non-magnetic construction needs checking beyond the removed magnets: the USB-C shell, connector plating, ESD parts, fasteners, cable shields and plated holes can all contain magnetic material. Copper-driven coils and the USB/3.3 V return currents still make local fields. The magnetic-field map should therefore include the actual connector and cable, not only the housing.

**Recommendation:** freeze the row count and target volume first. Use 64 × 23 only as an A0-compatible comparison; do not rewrite the A1b CAD to 64 nodes until the intended full array and row count are confirmed.

## 3. RF front end

**Supplied:** two orthogonal feeds on one driven hexagon, SPDT switch, one passive broadband patch, and an unresolved separate phase reference.

**Current A1b:** one driven 31.1 mm hex with **two orthogonal slant feeds at ±45° and radius 8 mm**, a **BGS13SN8 SP3T** providing two patch throws plus a CAL throw, and a separate 31.1 mm passive hex across a 6 mm gap. It is not a broadband-validated stack: the last full-wave-validated antenna is the 28.7 mm square P2 prototype, and the P2 square, not the HEX stack, remains the calibration anchor.

**Assessment:**

- The two-feed driven geometry is already present; that part of the update is consistent with A1b.
- **SP3T vs SPDT:** the current BGS13SN8 already gives two feeds **plus** a calibration throw for about $0.26–0.36 at typical quantities. An SPDT would drop a throw; if the two feeds occupy both throws, the CAL path must be moved to a separate coupler/antenna/reference design. No SPDT MPN or calibration topology was supplied. The claimed $0.30 SPDT line is not obviously cheaper than the current SP3T. Keep the SP3T unless a measurement shows a real RF advantage.
- **"Broadband" passive patch:** the update gives no band definition, dimensions, stack or S11/S21 data. The current stacked-patch model only predicts the 2.400–2.480 GHz band, and the passive-board FR4 loading is still not in a full-wave HEX model. "Broadband" is a target, not a demonstrated property.
- The phase reference is still unresolved. A new SPDT, magnetometer or bridge does not solve the shared clock/reference, calibration or coherent-TX problem.

The supplied first check — model the patch with the actual ground stack, passive PCB and terminated perimeter traces, with a coil-free control — is the right first RF test. It must be repeated for the SAWAIZ housing/coil stack before interpreting any field measurement as a magnetic or RF target response.

## 4. Resolution, PSF and the proposed viewer

The update's Fourier argument is correct:

- at 2.45 GHz, air wavelength `λ = c/f ≈ 122.36 mm`;
- spatial frequency magnitude `q = 2k sin(θ/2)`, with `k = 2π/λ`;
- at exact backscatter (`θ = 180°`), the shortest half-period is `π/(2k) = λ/4 ≈ 30.6 mm`;
- a 40 mm half-period corresponds to `θ ≈ 100°` of scattering.

But those are spatial-frequency bounds, not a promised measured resolution. The current 48-node A1b scalar model gives 38.1 mm horizontal and 41.3 mm vertical FWHM, with 64 / 68 mm equal two-target split. A0's 64 × 23 model gives 35.8 mm horizontal and 49.4 mm vertical FWHM. The original 40 mm number should be treated as a rounded target, consistent with the update's own warning that no two-point resolution has been demonstrated.

The update's requested comparison — central point scatterer, points midway to the wall and near it; X, Y and Z widths, sidelobes and two-target separation at 20, 30, 40, 60, 80 and 120 mm — is the right test. It has **not** been run here. A 5 mm or 10 mm reconstruction voxel grid is a sampling/display choice; it must not be reported as the physical resolution. Current A5 uses a 2.5 mm truth grid and a 5 mm inverse grid; those are not PSF numbers.

The proposed 3D viewer with 3D contrast volumes and XY/XZ/YZ slices is also not in the repository. The repository has 2D Born images plus analytical scalar multi-row PSF tables; it has no 3D Born volume to view. Sphere/cylinder/phantom illustrations were described as synthetic in the update. Before quantitative permittivity is read from any such viewer, phase errors, multipath, strong scatterers and the linearisation error must be tested; the current torso is a high-contrast Born stress test, not a quantitative patient reconstruction.

## 5. IQ compression, USB and the data path

### 5.1 Checked traffic arithmetic

For **one 64-node ring**, two feeds at each end, 64 complex frequency bins and 4 bytes per complex coefficient:

- directed paths: `64 × 63 = 4,032` per frequency;
- polarisation configurations: `4,032 × 4 = 16,128`;
- one scan: `16,128 × 64 × 4 B = 4,128,768 B ≈ 4.13 MB`;
- at 10 scans/s: `≈ 41.3 MB/s = 330.3 Mbit/s` aggregate, or **`64,512 B/scan/node × 10 = 5.16 Mbit/s` per node** before protocol, timestamps, calibration and noise metadata.

Those numbers match the update. They are for **one 64-node layer**. Extending the independent rows to 23 would be at least 23 × 4.13 MB ≈ 95 MB per scan, or about 7.6 Gbit/s aggregate at 10 scans/s before cross-row paths and hub overhead. The current A1b hub/backplane is not designed, so this is a topology gate, not just a firmware feature.

The 4 bytes per complex coefficient is an assumption (for example 8-bit I + 8-bit Q, or another 16-bit total format). State it explicitly: four bytes per **component** would double all the totals. The existing README's raw-IQ budget uses a 32-bit IQ word at 80 MSa/s, where 100 ms is 32 MB; that is a different streaming case. The update's 20 MSPS raw example would be 320 Mbit/s per receiver at 16 bits per sample, and 20 MSPS is itself hypothetical/decimated here: the open ESP-SDR C3 list uses 80, 40 and 16 MS/s. Native USB Full Speed is 12 Mbit/s line rate, not guaranteed bulk payload.

### 5.2 What the compression proposal can and cannot claim

On-node correlation/FFT extraction, carrier/timing correction and phase-aligned averaging are the right approach. The update correctly notes that:

- an FFT along angle/height preserves the number of samples unless modes are dropped;
- dropping low-order bins can remove real detail, not just noise;
- temporal differencing, low-rank models and quantisation need comparison against raw captures, not just residual inspection.

At `kR ≈ 31.4` for the 64-node, 1.22 m ring, 64 angular samples give roughly ±32 angular modes — right at the sampling limit. There is little excess oversampling for automatic high-order-mode removal. The current 48-node A1b ring has `kR ≈ 23.5` with 48 samples, also near Nyquist. The update's proposed 4–16× further reduction (relative to 330 Mbit/s) is explicitly unverified; it should be measured as reconstructed-detail loss, not assumed.

**Recommendation:** implement the estimator first on one node with one known transmitter, compare raw versus compressed phases and amplitudes, record actual USB throughput and phase drift, and retain occasional raw frames. A per-node payload of 5.16 Mbit/s at 10 scans/s is near the USB Full-Speed line rate, so the achievable payload margin and hub aggregation must be demonstrated.

## 6. Magnetic sensing and excitation

### 6.1 Sensor

The MMC5983MA is a 3-axis AMR magnetometer in a 3 × 3 × 1 mm LGA, with I²C (up to 400 kHz) or SPI (up to 10 MHz), 18-bit output, ±8 gauss full scale, a temperature sensor, SET/RESET degaussing and a 2.8–3.6 V supply. It is suitable for a one-node proof of concept.

Two datasheet details matter for this proposal:

- **Noise depends on bandwidth.** The headline 0.4 mG (40 nT) total RMS noise is at the BW=00 setting, limited to 50 Hz output. At BW=11 the noise is 1.2 mG (120 nT), with a maximum output rate of 580 Hz; 1000 Hz is a special setting. The proposed 20 kHz drive is **far outside** the magnetometer's acquisition band and must use the pickup-loop/ADC path.
- **Range and offsets.** ±8 gauss (≈800 µT) covers Earth's field, but the digital offset, temperature drift, sensor orientation and any residual magnetisation need calibration. SET/RESET is included specifically to clear offset and residual magnetisation; use it and characterise the cost/transient. A static map largely measures Earth's field and local currents; it is not automatically a map of target susceptibility.

The update's statement "192 components at 64 positions" is correct for **one ring** (64 × 3 axes). The full 23-row 1,472-node case would have 4,416 components, not 192; A1b's 1,104 nodes would have 3,312. No ring or full-cylinder magnetometer array was built or simulated here.

### 6.2 Sensitivity is the first go/no-go

The update's example field is about 0.56 nT at 600 mm from a three-turn 54 mm equivalent coil at 100 mA. A direct loop calculation with a 54 mm diameter, 600 mm on-axis distance and 100 mA gives about 0.63 nT, consistent with the quoted figure within the ambiguity of "54 mm equivalent." Against 40 nT RMS noise this is `0.56/40 ≈ 0.014` per sample.

If the noise were independent, reducing it to the signal level would need about `(40/0.56)² ≈ 5,100` averages for 1σ, or `(5×40/0.56)² ≈ 128,000` averages for 5σ. At the 50 Hz/0.4 mG setting that is roughly 102 s for 1σ and 42 min for 5σ, before drift, not counting the higher noise at faster output rates. Secondary target fields may be smaller than the direct 0.56 nT example, so this is a serious sensitivity gate, not a reason to claim magnetic imaging.

Geometry must be fixed before using that number. A 0.61 m-radius, three-turn loop at 100 mA gives roughly **310 nT** at its centre in the ideal on-axis approximation, about 7.7× the 40 nT noise. But the 64 local coils are not one large loop: their radial orientations and angular current weights determine whether they add or cancel. The note should state whether the transmitter is one perimeter loop, one coil per module, or a segmented coil, and at what distance/orientation the "600 mm" field is defined.

### 6.3 Pickup loops and ADC

The 20 kHz pickup-loop experiment is separate from the MMC5983MA path. As an order-of-magnitude check, a five-turn 54 mm loop in a 0.56 nT, 20 kHz field gives an ideal induced EMF of about 0.8 µV. A 12-bit ADC with a 3.3 V full scale has a 0.806 mV LSB, so that signal is about 0.001 LSB; a gain of roughly 10³ would be needed just to reach one LSB, and much more for a useful reading. The update's "optional" amplifier is therefore likely to be essential at its own sensitivity example unless the target field is much larger. An unprotected ADC input next to an H-bridge also needs clamping, filtering and careful grounding.

The update's proposed single-turn, five-turn and figure-eight gradiometer comparison is sensible. A figure-eight rejects uniform background but also changes the null and calibration; all loops should be measured with one channel selected at a time, as proposed. The ADC scans sequentially, so phase-sensitive detection needs either a stable synchronised TX or sufficient oversampling; measure the actual phase and settling.

### 6.4 Driver and coil current

- **TC118S candidate:** a single-channel H-bridge in SOP-8, 1.8 A continuous / 2.5 A peak, about 1.6 Ω on-resistance, absolute maximum supply 7.2 V. It is a low-cost toy-motor-class driver. At 100 mA its 1.6 Ω drop is only 0.16 V and the device loss is small; at its rated currents the package/thermal rating becomes the limit. It has thermal/overcurrent protection but no accurate current regulation.
- **DRV8837 alternative:** 1.8 A maximum, 280 mΩ total RDS(on), 1.8–11 V motor supply, 2 × 2 mm WSON, OCP/UVLO/thermal shutdown, nSLEEP. It is a stronger, better-protected part; LCSC pricing seen for the DRV8837CMS/DRV8837CDSGR is roughly $0.13–0.20 at small quantities, materially above the supplied $0.058 TC118S line. The SOP-8 TC118S is easier to assemble; the 2 × 2 mm WSON needs good thermal/assembly control.

Neither part is a current source. A three-turn 54 mm coil can have sub-ohm resistance and very low inductance, so a 5 V H-bridge with a simple on/off command may draw far more than 100 mA. The design needs a series resistance/inductance, PWM duty control, or an active current loop; the update's "verify current limiting, switching rate, decay and heating" is mandatory. The TC118S has no separate logic supply; check 3.3 V logic thresholds and inductive-kick/recirculation. Reserve the ADC current input and budget a shunt/amplifier: the $0.09 "ADC conditioning" line does not obviously include gain.

Current alone is a ring-power question. If all 64 nodes drew 100 mA continuously, the coil supply would be 6.4 A at 5 V (32 W) before electronics and hub losses; 1,472 nodes would be 147 A / 736 W. Grouped/pulsed excitation reduces the average, but the instantaneous driver and hub budget needs a defined duty cycle.

### 6.5 Pin and ADC budget

The current A1b draft netlist uses `GPIO0` and `GPIO1` (ADC1 channels 0 and 1) for the BGS13SN8 SEL1/SEL2 lines, and `GPIO2` (ADC1 channel 2) for the strap. The ESP32-C3FH4's in-package flash uses GPIO12–17, USB uses GPIO18/19, and GPIO11 is the flash-supply pin. In the draft, the only free ADC1 inputs are therefore **GPIO3 and GPIO4** (channels 3 and 4); GPIO5 is the single ADC2 channel and cannot be relied on for analog acquisition — the ESP-IDF C3 documentation advises that ADC2 readings can fail while Wi-Fi is running and that C3 ADC2 one-shot/continuous operation is not stable/unsupported.

The new functions nominally need two I²C pins, two bridge-control pins (plus optional nSLEEP), at least two pickup-loop ADC1 inputs and a TX-current ADC input. Multiple loops plus current cannot fit in the two free ADC1 channels as currently wired. Freeing ADC1 channels by moving the RF-switch control lines is plausible, but the A1b board is already a draft with 19 DRC violations and 19 unconnected pads, has no independent schematic/ERC, and has no spare analogue mux. A3 already warned that I²S/PDM mic, IMU I²C and switch control have to fit the same C3FH4 pin budget. **No pin map was supplied with the SAWAIZ update.** A one-node schematic and pin allocation is a prerequisite to any 64-node or 1,472-node claim.

## 7. Passive RF EMI, static and driven magnetic experiments

The update adds three things that are separate from active microwave scattering:

1. **Passive RF emission localisation:** receive-only direction-finding of an external 2.4 GHz emitter with the patch ring. This is feasible in principle with a phase-coherent receiver, but it is a new inverse problem with unknown emissions, multipath and calibration. The existing Born code does not model an ambient source. Start with a known reference transmitter and one calibrated ring; do not call it passive tomography until tested.
2. **Static vector-field mapping:** 3-axis magnetometers around the boundary. This measures Earth's field plus all local currents and offsets, so differential/controlled excitation and a magnetic calibration are needed. A single ring has weak vertical/localisation information; multiple rows add baselines. Static magnetic inverse problems are ill-posed and no magnetic forward/inverse model exists in this repository.
3. **Driven magnetic response:** low-frequency coil excitation and magnetometer/pickup-loop detection. This is a genuinely different modality from microwave permittivity imaging. It must be calibrated and reported separately, as the update's final prototype check says.

The passive-RF EMI idea is useful as an engineering diagnostic: compare emissions from powered boards under different loads/shielding with the patch and a controlled near-field probe. But component-level near-field mapping or reconstructing arbitrary internal board currents from boundary measurements is beyond what the proposed boundary measurements establish, as the update itself notes. The absence of a radome makes the near field accessible in a bench test but also means emissions/interference from coils and H-bridges can enter the RF path; measure them together, not only one at a time.

## 8. First prototype checks

The four checks in the update are good and should be kept in this order:

1. **RF patch with actual ground stack, passive PCB and terminated perimeter traces; compare with a coil-free control.** Check matching, isolation, vector fields and phase centre. The current P2 28.7 mm square full-wave result is the only validated antenna; the HEX stack is still analytical. Adding coils/magnetometers and the retained BGS13SN8 SP3T must be included in that model.
2. **Low-frequency coil coupling and ground-plane eddy currents separately.** Measure feedthrough, ADC recovery after pulses and sensor noise with USB, Wi-Fi and the bridge individually enabled. Add: current-limit validation, coil heating, bridge recirculation/decay, and magnetic-field safety/saturation checks.
3. **Repeatable complex RF acquisition on the selected C3 silicon.** Compare background subtraction and compression against raw captures. Add: actual USB throughput, timestamps, phase drift and calibration validity across switching. Confirm the exact C3 part (the project uses ESP32-C3FH4) and the raw-IQ firmware path.
4. **Only then grouped excitation**, after a repeatable target-induced change is above drift and direct coupling. Keep microwave and magnetic reconstruction tests separate until both are calibrated.

Suggested explicit go/no-go measures: a pre-agreed direct-field subtraction floor, target-induced change (nT or µV) above the measured drift/noise, stable H-bridge current to better than the experiment's tolerance, no magnetometer saturation, and a closed RF link budget with the coils/bridge powered. No such data exist yet.

## 9. Cost snapshot

The CSV arithmetic is internally consistent: the listed items sum to **$6.588 per node** and **$421.632 for 64 nodes**. The stated $422 is the rounded 64-node total. The magnetic receiver items are $1.56 + $0.04 = **$1.60 per node**, about 24 % of the total: $102.40 per 64-node ring, $1,766 for 1,104 nodes, $2,355 for 1,472 nodes.

Scaling the same per-node BOM, with all the caveats below:

| Node count | Cost at $6.588/node |
|---|---:|
| 64 (one 64-node layer) | $421.63 |
| 1,104 (A1b 48 × 23) | $7,273.15 |
| 1,472 (A0/SAWAIZ 64 × 23) | $9,697.54 |

The update itself excludes hubs, cables, shipping, taxes, labour and optional amplifiers. It also has a $0.000 "PCB coils incremental estimate", no line for extra PCB layers, and an unspecified $0.90 "remaining electronics" line. That $0.90 has to cover whatever is not itemised — the current A1b USB-C receptacle alone is about $0.68–0.77, plus an LDO about $0.09–0.13, crystal, ESD and decoupling. The source states the magnetic/ADC budget leaves little for gain, precision sensing or extra layers, and it does not recheck prices/stock; this must be treated as a planning snapshot, not a quote.

The 64-node CSV is a single-ring cost. It does not establish the cost of a 23-row cylinder, with its 4,416 magnetometer axes and much larger coil current and hub. A DRV8837 instead of TC118S would add roughly $0.06–0.14 per node at the prices seen, before its WSON assembly/thermal considerations.

## 10. Decision taken and remaining gates

The decision on 27 December 2026 selected the 64-module size, one 64-node ring first, and the full magnetic front end; the implementation is documented in [A11](A11-sawaiz-prototype.md). The following gates remain:

1. **The RF stack is retained, not re-optimised.** The existing two-feed, 31.1 mm hex patch stack and BGS13SN8 SP3T with its CAL throw are the starting point. A full-wave/measurement case with the coil/pickup copper and bridge present still needs to be made; "broadband" is not established.
2. **One-node electrical bring-up is still required before the ring build.** The concept CAD populates every node, but the pin map, ADC1 allocation, I²C, current limit, shunt/gain, coil return path, ADC protection, magnetometer calibration and self-field subtraction must be proven on one module.
3. **Separate the experiments.** RF EMI diagnostics, static magnetic mapping and driven magnetic response are different measurements. The current Born microwave code does not model them; do not combine them into one reconstruction claim until each is calibrated.
4. **Treat the data rate and sensitivity as tests, not specifications.** The 5.16 Mbit/s/node and 0.56 nT examples are calculated from the stated assumptions; the former is a substantial fraction of the USB Full-Speed line rate before overhead, and the latter is below single-sample magnetometer noise. A one-ring prototype is justified; a full-cylinder commitment is not yet.
5. **Stacking is deferred.** The one-ring CAD has no elevation resolution. The scalar option closest to 40 mm both ways is 33 rings (2,112 nodes), with 23, 31 and 35 rows in the table above; none is part of this first build.
6. **Logo:** supply a vector asset if the described mark should be added to the README or CAD; the supplied ZIP contains only the description.
