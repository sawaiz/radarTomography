# A13 — Reference 60 mm concentric dual-band tile: calculations and feasibility

**Source:** [SAWAIZ_60mm.pdf](SAWAIZ_60mm.pdf) (supplied 27 December 2026). The PDF is an **antenna/coil study only**: it explicitly omits feed routing, matching, ground clearances, components and mounting. This note is a first-order calculation check, not a full-wave result and not an adopted design. The current selected C5 desktop baseline remains [A12](A12-c5-desktop.md).

> **Corrected by [A16](A16-ideal-c5-unit.md).** This note originally (i) treated the 2.59 GHz ring pair as a broadside candidate and (ii) used the full trace width as a half-width, which doubled the turn pitch. The vector PDF has TX/RX pitches of 0.54/0.32 mm. The corrected coil geometry has a 0.64 mm **gap**, not an overlap; its area gains and clearances are updated below. The 2.59 GHz pair is azimuthally n=2 and has a **broadside null**; the ring's usable dual-polarised broadside mode is n=1 and needs A16's air-suspended stack.

The PDF proposes a 60 mm-across-flats tile with:

- a **14 mm central 5 GHz hex patch**;
- a **42 mm outer / 22 mm inner 2.4 GHz hex ring**, i.e. 10 mm wide with a 4 mm gap to the patch;
- **3-turn TX coil** at 58 mm outer-trace centreline, 0.38 mm trace / 0.16 mm gap;
- **5-turn RX coil** at 56 mm outer-trace centreline, 0.18 mm trace / 0.14 mm gap;
- TX on **L1 (front, RF+TX)** and RX on **L4 (rear, coil only)**;
- trial H/V feeds: 5 GHz `(3,0)` / `(0,3)`; 2.4 GHz `(16,0)` / `(0,18.5)` mm.

The user's accompanying configuration also calls for **two identical broadband SPDT switches**, a 3-turn TX, a 5-turn RX (no 1-turn loop), MMC5983MA, ESP32-C5HF4, a four-layer PCB, an optional passive stacked antenna PCB and a two-piece PETG housing without magnet.

## 1. Geometry/clearance check

The PDF's own clearances check out:

| Coil | Turns | Trace / gap (mm) | Outer edge AF (mm) | Board clearance (mm) | Inner edge AF (mm) |
|---|---:|---:|---:|---:|---:|
| TX | 3 | 0.38 / 0.16 | 58.19 | **0.905** | 56.73 |
| RX | 5 | 0.18 / 0.14 | 56.09 | **1.955** | 54.63 |

The full trace width extends `trace/2` either side of a turn centreline, and adjacent centrelines differ by `trace + gap`. The corrected geometry therefore leaves **0.64 mm between the TX inner edge and the RX outer edge**—they do **not** overlap. The PDF still places TX on L1 and RX on L4; that now serves coil routing, ground and independent drive rather than a geometric clearance requirement. The 1.6 mm board separation still matters for mutual coupling.

The 5 GHz patch is 14 mm; the 2.4 ring inner edge is 22 mm, leaving `(22−14)/2 = 4 mm` radial gap as stated.

## 2. 2.4 GHz ring mode: the main feasibility question

Using the same scalar cavity/eigenmode calibration as the existing 31.1 mm solid-patch model, the 42/22 ring has these low-mode pairs:

| Ring mode pair | Azimuthal n | k (mm⁻¹) | Scaled frequency |
|---|---:|---:|---:|
| Lowest pair | **1** | 0.0589 / 0.0592 | **1.31 / 1.32 GHz** |
| Next pair | **2** | 0.1166 / 0.1170 | **2.59 / 2.60 GHz** |
| Next pairs | 3 | 0.1639 / 0.1829 | 3.65 / 4.07 GHz |

So the 42/22 ring is **not a fundamental 2.4 GHz patch at all**: its n=1 broadside pair is near 1.3 GHz. The next pair is n=2, which has a **broadside null** because the integral of its cos(2φ) magnetic-edge current vanishes on axis. It is not a target-facing broadside mode. A 90° H/V feed pair also leaves the n=2 pair effectively rank one; n=2 excitation would need 45° feed separation, which still does not make it broadside. The scalar "tune outer to 46 mm" calculation in the original version was scaling this unusable n=2 pair and must not be used as a 2.44 GHz broadside design.

[A16](A16-ideal-c5-unit.md) resolves the mode by putting the ring on an **air-suspended 0.8 mm carrier**: 5 mm of air plus the circuit-board dielectric lower the effective permittivity from 4.3 to about 1.20, moving the n=1 broadside pair to the 2.4 GHz region. The PDF itself says "Check the 2.4 GHz broadside mode and both H/V patterns with the coils terminated."

**Required before adoption:** a full-wave study with the 5 GHz patch, both H/V feeds, the coil copper and the chosen stack. Do not treat the 42/22 ring on a directly grounded FR4 tile as a drop-in 2.4 GHz replacement.

## 3. 5 GHz patch

On the current 1.2906 mm FR4 stack, the existing hex-patch model gives:

| Hex width AF | Scalar resonance |
|---:|---:|
| 13.0 mm | **5.79 GHz** |
| 13.7 mm | 5.50 GHz |
| 14.0 mm | **5.39 GHz** |
| 14.58 mm | 5.18 GHz |

Thus the PDF's 14 mm patch is a **5.4 GHz-range** element on the current stack, not a 5.8 GHz replacement; 13 mm is the current 5.8 GHz estimate. The PDF does not specify the 5 GHz centre/channel or its L1–ground separation, so this comparison is conditional. Choose the target channel before freezing the patch; a broad 5.18–5.885 GHz requirement needs a broadband/multi-resonant element, not one 14 mm patch.

## 4. Physical benefits

### 4.1 Aperture/copper area

| Feature | Current C5 (A12) | PDF tile | Change |
|---|---:|---:|---:|
| 2.4 GHz copper | 31.1 mm solid patch: 837.6 mm² | 42/22 mm ring: 1,108.5 mm² | **+32.3 %** copper area |
| 5 GHz patch | 13 mm: 146.4 mm² | 14 mm: 169.7 mm² | **+16.0 %** |
| Main board | 56 mm AF: 2,715 mm² | 60 mm AF: 3,118 mm² | **+14.8 %** |

Copper area is not gain or bandwidth. The larger 2.4 ring has more copper, but on a directly grounded FR4 board the 2.4 GHz pair is n=2 and not broadside; A16's air stack is what makes it usable. The 16-node array PSF is set mainly by the ring geometry: growing a 16-node ring from 60 mm to 64 mm module pitch leaves the scalar PSF at ~33.1 mm (2.4 GHz) and ~13.9 mm (5.8 GHz) in this model.

### 4.2 Magnetic coils

Using the same turn counts and comparing mean hexagonal turn areas:

- TX loop area/moment: **+20.2 %** versus the current C5 3-turn set.
- RX loop area/moment: **+49.8 %** versus the current C5 five-turn set, or **+21.0 %** against the current five-turn **plus** one-turn combination (the PDF drops the 1-turn loop).
- Both coils are pushed to the rim (TX outer edge 58.19 mm, RX outer edge 56.09 mm on a 60 mm board), with 0.905 / 1.955 mm clearances.

Those are geometric sensitivity indicators (`N` and loop area), not measured nT or µV. The larger coils and the close TX/RX spacing will change direct coupling, self-field subtraction, eddy-current loss and noise; only bench/EM work can establish net benefit. A16 also shows why trace width matters: the 0.18 mm RX has 2.46 Ω DC resistance against 0.54 Ω for a 0.8 mm RX in the same area. Area alone is not SNR. The optional passive stacked antenna PCB does not affect these coil numbers.

### 4.3 Component space

The PDF omits components, feeds, matching and mounting. The annulus between the 42 mm ring and the corrected RX inner edge is about **1,057 mm²**; the corresponding current 31.1-patch-to-loop annulus is about **719 mm²**. So the larger board/ring does not obviously eliminate component space, but C5, switches, USB-C, magnetometer, H-bridge, feeds and matching still need a real placement/keepout study. The PDF's L1 RF+TX and L4 RX allocation also has to be reconciled with component placement.

## 5. Two identical broadband SPDT switches

The natural part is the **Infineon BGS12WN6** (active; the older BGS12SN6 is discontinued): SPDT, 0.05–9 GHz, 26 dBm, 1.65–3.6 V, 6-pin TSNP. The existing BGS13SN8 is SP3T with a CAL throw; the SPDT uses both throws for the two polarisations and has **no CAL throw**. The two 5 GHz feeds and CAL would need a separate calibration provision; the two 2.4 GHz feeds also lose the switch's CAL throw.

LCSC showed the BGS12WN6 at roughly **$0.19 at 500+** and higher at small quantities; BGS12SN6 listings were around $0.37–0.46 at 10+ before its discontinuation. Replacing two $0.30 switch lines with two SPDT is a cost uncertainty, not a saving.

The two SPDT switches can be identical and each selects one of two feed polarisations. The C5 is 1T1R and the bands are time-shared, so the two polarisations within a band are sequential. The H/V polarisation isolation of the 5 GHz patch and the 42/22 ring is unverified.

## 6. Board and housing

A 60 mm-across-flats board does **not** fit the current 60 mm housing, whose PCB opening is 56 mm. With a 2 mm radial wall, the module would grow to **64 mm AF** (reference board corner span 69.28 mm is already the current housing's outer corner span). A 16-node ring of 64 mm modules would have a module-centre diameter of about **328.05 mm** instead of 307.55 mm. It is still a desktop ring, but the mechanics, pitch and housing change.

The PDF's 60 mm board is an antenna/coil tile; it is not a complete electronic module. It omits feeds, matching, components and mounting. If the C5 and switches cannot share the L1/L4 layers with the RF patches and coils, a separate active board/connector stack is required and adds cost. The optional passive stacked antenna PCB is not included in these calculations.

## 7. Cost planning

Starting from the current selected 16-node C5 ring ($130.59–$136.01 at C5 price tiers, before optional items):

| Item | Planning effect |
|---|---:|
| Drop the separate 56 mm passive patch PCB | −$4.00 per ring |
| Grow main board 56 → 60 mm AF (area-scaled from the $1.30 line) | +$3.08 per ring |
| Grow housing 60 → 64 mm AF (area-scaled from the $0.20 line) | +$0.44 per ring |
| Two BGS12WN6 SPDT at $0.30 each (same switch line) | no delta |
| **Result before optional/uncertain items** | **$130.10–$135.53 per 16-node ring** |
| Same, with BGS12WN6 at $0.19–$0.46 each | **$126.58–$140.65** |

All are planning estimates: they use area scaling, not a JLC quote. This table assumes the separate passive patch PCB is dropped. [A16](A16-ideal-c5-unit.md) instead keeps a **required** 0.8 mm suspended antenna/coil carrier, so its BOM retains that board and adds the larger board/housing and switch deltas separately. Excluded here are the optional stacked board, any separate active board/connections, feed/matching parts, hubs, cables, shipping, taxes, labour and assembly. The tile geometry itself is not a large BOM increase; the uncertainty is in switches, carrier/stack needs and mechanical redesign.

## 8. Recommendation

Do not adopt the 42/22 ring on a directly grounded FR4 board. The usable n=1 mode is at 1.3 GHz, and the 2.6 GHz pair is n=2 with a broadside null. Do not tune that pair to 2.44 GHz and expect a broadside dual-polarised antenna.

[A16](A16-ideal-c5-unit.md) is the follow-up:

1. Put the ring on an **air-suspended 0.8 mm passive carrier** 5 mm above the active-board ground. That moves the n=1 pair to 2.46 GHz in the first openEMS validation; a 2.44/2.47 GHz target is obtained by trimming the gap or outer dimension.
2. Use a **5.8 GHz 13 mm patch on the active board**, inside the carrier's 22 mm aperture. For 5.4 GHz, the 14 mm PDF patch is the starting point, but the whole frequency plan must change.
3. Use the **60 mm board / 64 mm housing** as the signal-first choice, or 56 mm / 60 mm as the compact fallback. The 2.4 GHz ring and 5 mm air gap are unchanged; only the rim coils and array diameter differ.
4. For 80 MHz at 2.4 GHz, add the second, correctly coupled ring about 8.1 mm in front. For the single-ring base, matched −10 dB bandwidth is only about 50 MHz.
5. Use the **BGS12WN6 SPDT pair** deliberately: two feed throws, no CAL throw; add a separate calibration provision.

The geometry retains the PDF's real benefits—the 42/22 aperture, central 5 GHz patch and larger coils—but the ring's mode and the TX/RX trace widths both required correction. The full geometry, openEMS validation, coil SNR comparison and cost are in [A16](A16-ideal-c5-unit.md).

Files: [study summary](../../results/sawaiz_60mm_study/summary.json) · [calculation script](../../sawaiz_60mm_study.py) · [source PDF](SAWAIZ_60mm.pdf).
