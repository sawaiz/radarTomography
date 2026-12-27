# A13 — Reference 60 mm concentric dual-band tile: calculations and feasibility

**Source:** [SAWAIZ_60mm.pdf](SAWAIZ_60mm.pdf) (supplied 27 December 2026). The PDF is an **antenna/coil study only**: it explicitly omits feed routing, matching, ground clearances, components and mounting. This note is a first-order calculation check, not a full-wave result and not an adopted design. The current selected C5 desktop baseline remains [A12](A12-c5-desktop.md).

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
| TX | 3 | 0.38 / 0.16 | 58.38 | **0.81** | 55.46 |
| RX | 5 | 0.18 / 0.14 | 56.18 | **1.91** | 53.26 |

The TX and RX envelopes **overlap in projection by 0.72 mm across flats**; they therefore cannot share one layer. The PDF puts TX on L1 and RX on L4, which makes the overlap possible. This is a real benefit of the layer split, but it also means the two concentric coils are separated by only the 1.6 mm board and will have direct mutual coupling to characterise.

The 5 GHz patch is 14 mm; the 2.4 ring inner edge is 22 mm, leaving `(22−14)/2 = 4 mm` radial gap as stated.

## 2. 2.4 GHz ring mode: the main feasibility question

Using the same scalar cavity/eigenmode calibration as the existing 31.1 mm solid-patch model, the 42/22 ring has these low-mode pairs:

| Ring mode pair | k (mm⁻¹) | Scaled frequency |
|---|---:|---:|
| Lowest pair | 0.0589 / 0.0592 | **1.31 / 1.32 GHz** |
| Next pair | 0.1166 / 0.1170 | **2.59 / 2.60 GHz** |
| Next pairs | 0.1639 / 0.1829 | 3.65 / 4.07 GHz |

So the 42/22 ring is **not a fundamental 2.4 GHz patch**. The intended 2.4 GHz broadside mode would be the next higher-order degenerate pair; at the PDF size this scalar model places that pair near **2.6 GHz**. Holding the inner 22 mm and scaling the outer diameter to the existing 2.48 GHz solid-patch reference suggests an outer diameter around **45 mm**; keeping a 2.44 GHz centre suggests about **46 mm** (first-order only). That would make the ring 11.5–12 mm wide while still leaving room before the coils.

The lowest ring pair is near 1.3 GHz. In a quick eigenvector sampling at the PDF's H `(16,0)` and V `(0,18.5)` feed points, both lower and upper mode families have nonzero field there. A feed/matching network tuned for 2.4 GHz may suppress the lower mode, but that is not established. The PDF itself says "Check the 2.4 GHz broadside mode and both H/V patterns with the coils terminated." This is the largest risk in the proposal.

**Required before adoption:** a full-wave eigenmode/impedance/pattern study of the annular ring with the 14 mm patch, both H/V feeds, the coil copper and the chosen stack. Do not treat the 42/22 ring as a drop-in 2.4 GHz replacement for the 31.1 mm solid patch.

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

Copper area is not gain or bandwidth. The larger 2.4 ring may support a larger effective aperture and the larger 5 GHz patch may improve its aperture, but the ring is a higher-order-mode design and the final gain/bandwidth is uncalculated. The 16-node array PSF is set mainly by the ring geometry: growing a 16-node ring from 60 mm to 64 mm module pitch leaves the scalar PSF at ~33.1 mm (2.4 GHz) and ~13.9 mm (5.8 GHz) in this model.

### 4.2 Magnetic coils

Using the same turn counts and comparing mean hexagonal turn areas:

- TX loop area/moment: **+18 %** versus the current C5 3-turn set.
- RX loop area/moment: **+46 %** versus the current C5 5-turn set (and the PDF drops the 1-turn loop).
- Both coils are pushed to the rim (TX outer edge 58.38 mm, RX 56.18 mm on a 60 mm board), with the official clearances above.

Those are geometric sensitivity indicators (`N` and loop area), not measured nT or µV. The larger coils and the TX/RX overlap will change direct coupling, self-field subtraction, eddy-current loss and noise; only bench/EM work can establish net benefit. The optional passive stacked antenna PCB does not affect these coil numbers.

### 4.3 Component space

The PDF omits components, feeds, matching and mounting. The annulus between the 42 mm ring and the RX inner edge is about **929 mm²**; the corresponding current 31.1-patch-to-loop annulus is about **719 mm²**. So the larger board/ring does not obviously eliminate component space, but C5, switches, USB-C, magnetometer, H-bridge, feeds and matching still need a real placement/keepout study. The PDF's L1 RF+TX and L4 RX allocation also has to be reconciled with component placement.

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

All are planning estimates: they use area scaling, not a JLC quote. Excluded are the optional passive stacked antenna PCB, any separate active board/connections, feed/matching parts, hubs, cables, shipping, taxes, labour and assembly. The larger board/housing may also change the hub/mechanical design. The main conclusion is that the tile geometry itself is not a large BOM increase; the uncertainty is in switches, optional boards, separate-board needs and mechanical redesign.

## 8. Recommendation

Do not adopt the 42/22 ring exactly as drawn for 2.4 GHz without EM/measurement. First:

1. **Tune/verify the 2.4 ring** for the chosen centre (roughly 46 mm outer with 22 mm inner for 2.44 GHz in this scalar model), and confirm the desired higher-order broadside pair, H/V isolation, lower-mode rejection and feed impedance with the 14 mm patch and coils present.
2. **Choose the 5 GHz target.** For 5.8 GHz use the ~13 mm patch; for a 5.4 GHz design the 14 mm patch is the starting point. Covering the full 5.18–5.885 GHz range needs a broadband element.
3. **Decide the physical stack.** A 60 mm antenna board requires a ~64 mm housing (or a larger custom housing); otherwise the tile must be an optional stacked antenna PCB with a different active-board arrangement. The PDF's L1/L4 coil allocation and omitted components need a real placement/keepout/stackup study.
4. **Use the BGS12WN6 SPDT pair deliberately.** It gives two identical broadband SPDT switches, but reduces the switch to two feed throws: add a separate calibration provision and verify the 2.4/5 GHz throws.
5. **Bench/EM first:** ring mode/impedance, TX/RX mutual coupling with the overlapping L1/L4 coils, magnetometer self-field, and a full-wave 2.4/5 GHz pattern with the coils terminated.

The geometry has real potential benefits—larger 2.4 aperture, larger 5 GHz patch and substantially larger magnetic coils—but the 42/22 ring is a higher-order-mode candidate with a lower mode near 1.3 GHz, and the 60 mm board changes the housing/module size. Those must be resolved before it replaces the current baseline.

Files: [study summary](../../results/sawaiz_60mm_study/summary.json) · [calculation script](../../sawaiz_60mm_study.py) · [source PDF](SAWAIZ_60mm.pdf).
