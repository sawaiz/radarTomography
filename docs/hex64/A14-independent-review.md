# Independent review of current SAWAIZ progress

> **Follow-up:** the annular-mode question in item 6 has been checked further. [A16](A16-ideal-c5-unit.md) identifies the 2.59 GHz pair as n=2 with a broadside null and moves the n=1 pair into band with a suspended carrier. The user selected 60/64 and A16 now has concept CAD/renders. This review remains the record of the 08cb3e6 state.

Reviewed repository through 08cb3e6. Attribution to DeepSeek is inferred from the user's request, not established by file metadata. This reviews the recorded proposals and code. C5 geometry/planning checks pass, but these tests do not establish RF or magnetic performance. Untracked em/hex60 was inspected without modification.

## Priority findings

1. Coherence is the principal feasibility gate. ESPARGOS demonstrates calibrated arrays, but that does not establish a working C5 multi-node TX implementation. Demonstrate two receivers observing one source, reference correction, channel changes, resets and temperature drift before freezing the module/hub interfaces. Then test sequential TX with a reference receiver. Shared clock alone does not remove RF-chain offsets.
2. The torso experiment uses high-contrast tissue in a linear Born model. Its assumed receiver noise is relative to synthetic scattered power. Thus it cannot establish depth, link budget or hardware dynamic range. Generate held-out data with a different physical forward model, starting with a small dielectric object, and sweep noise in receiver-referred units. Retain the Born test as a software regression.
3. The 5.8 GHz 13.9 mm FWHM is a central scalar result. The stored two-target split is 24 mm. Map PSF peak sidelobes, ambiguity and two-target separation throughout the volume, with phase errors and element patterns, before claiming imaging resolution. Sparse 16-node sampling needs particular attention at 5.8 GHz.
4. A single planar ring has mirror ambiguity above/below its plane and vanishing first-order height sensitivity at the central plane. The blanket phrase 'no vertical resolution' is too strong. A known half-space, patterns or finite bandwidth can supply some height information, although robust unconstrained 3D imaging needs elevation diversity. A second height or mechanical translation is an inexpensive experiment.
5. The 5 GHz patch placed in front of the 2.4 GHz patch changes electromagnetic boundary conditions. Validate one combined tile, including real feed paths, inactive switch terminations, ground and coils. The isolated optimized antenna cannot be carried forward as a validated dual-band design.
6. A13 correctly questions the annular mode. However, calling its higher-order pair the intended broadside mode requires far-field evidence. Scalar eigenfrequency and feed overlap alone do not establish radiation pattern or useful polarization. Increased copper area is not demonstrated effective aperture.
7. Magnetic imaging requires an actual pickup front end, current measurement and drive/feedthrough cancellation. Magnetometer bandwidth and pickup-loop detection are different paths. Test one coil/receiver with a conductive reference target and quantify secondary field over direct coupling before duplicating sixteen nodes. Include PCB ground-plane shielding and eddy currents in the model.
8. The 8 W coil figure assumes 100 mA drawn from 5 V per node continuously. With PWM current regulation, supply current is not generally equal to winding current. Derive coil resistance, inductance, RMS current, driver losses and duty cycle. Radially oriented coils may cancel at the center under symmetric drive; calculate the actual field vector for each excitation.
9. A2's N-squared coherent gain requires a stated power normalization. At equal per-node power, ideal directional power can scale as N² while total transmitted power rises by N. At fixed total power the ideal directional gain is N. Compare acquisition methods at equal energy, time and receiver noise, including coding/crosstalk. Do not promise N² free SNR.
10. A10's parenthetical byte example is wrong. Eight-bit I plus eight-bit Q occupies two bytes, not four. Four bytes per complex value means, for example, int16 I plus int16 Q. Also keep 1.2288 Mbit/s/node at 10 scans/s consistent with the separate 0.512–2.56 s four-channel/four-polarization scan schedule. Those scan modes do not sustain 10 complete scans/s at the assumed slot rates.

## Best next experiments

* Two receivers, one known source and a reference path. Measure complex repeatability versus capture duration, retuning and switch state. Establish allowable phase/amplitude error from a reconstruction sensitivity sweep.
* One combined dual-band tile. Use equation screening first, then a small number of full-wave tests with ports, losses, patterns and mesh checks. Compare with spatially separated 2.4/5 GHz radiators as a lower-coupling baseline.
* One magnetic TX/RX pair with current sensing, low-noise amplification, filtering and synchronous detection. Repeat with target absent/present and with radio/USB on/off.
* One 16-node ring only after the above. Use known point targets, held-out positions and a second ring height to test ambiguity. Keep raw reference captures alongside compressed coefficients.

## Questions that change the design

* Is the first success criterion a calibrated 2D image of simple bench objects, or penetration into a lossy target? Define target, depth and two-target separation.
* Is coherent simultaneous TX essential, or will calibrated sequential TX meet the first milestone?
* Which calibration injection path survives the proposed SPDT change? Removing CAL should be evaluated as an instrument-level change.
* What measured secondary magnetic signal is expected at the desktop ring's center, with what target and drive frequency?

Sources checked

* https://github.com/ESPARGOS/esp-sdr
* https://espargos.net/docs/calibration.html

No CAD changes were made by this review. The previous via update is already recorded in commit 0e13935; the earlier chat status describing it as uncommitted was stale.
