# A12 — SAWAIZ C5 16-node desktop prototype

Current acquisition decision is calibrated sequential TX. Preserve clock, synchronization and RF calibration interfaces for future simultaneous TX. [A15](A15-sequential-calibration.md) defines the current plan and supersedes simultaneous-TX-first recommendations below.


**Decision (27 December 2026):** switch the desktop build to **ESP32-C5** and add a dedicated **two-polarisation 5.8 GHz antenna**; make the prototype a **16-node, one-ring desktop array**. The same 60 mm SAWAIZ module, its already-optimised two-feed 2.4 GHz patch stack, and its full magnetic front end were retained in this A12 step. The 64-node C3 one-ring in [A11](A11-sawaiz-prototype.md) is the larger scale-up concept.

> **Superseded by the selected [A16](A16-ideal-c5-unit.md) 60/64 geometry (27 December 2026).** The user accepted the A16 60 mm board / 64 mm housing cell with the 0.8 mm, 5 mm-air-spaced 2.4 GHz ring carrier, 13 mm 5.8 GHz patch on the active board, and revised rim coils. A16 now has concept SolidCraft CAD and renders. A12 is retained as the **56/60 compact historical baseline** and the previous 31.1 mm solid-stack 5.8 GHz study; it is no longer the selected physical geometry.

**Status:** concept CAD, renders and analytical planning only. There is no C5 board, schematic/ERC, dual-band full-wave model, 5 GHz feed design, magnetic calibration or bench data. The 5 GHz patch placement below is a concept; its feed/return and its interaction with the 2.4 GHz aperture are **not** validated.

> **Reference tile:** the supplied [SAWAIZ_60mm.pdf](SAWAIZ_60mm.pdf) (60 mm board, 42/22 2.4 GHz ring, 14 mm 5 GHz patch, rim coils) is assessed in [A13](A13-60mm-concentric-tile-study.md). It was not adopted as drawn.

> **Selected successor:** [A16](A16-ideal-c5-unit.md) uses 60 mm board / 64 mm housing (56/60 compact fallback) with a **required 0.8 mm 2.4 GHz ring carrier suspended 5 mm above ground**, a 13 mm 5.8 GHz patch on the active board inside its aperture, and 0.38/0.8 mm TX/RX traces. Its air-ring mode is validated in openEMS; the concept CAD and renders do not establish gain, pattern, matching or dual-band coexistence.

## 1. What the C5 changes

The ESP32-C5 series is a dual-band 2.4/5 GHz Wi-Fi 6 SoC with Bluetooth LE 5 and 802.15.4/Thread. The relevant differences from the C3 are:

- **Separate RF ports:** `ANT_2G` is pin 42 and `ANT_5G` is pin 48. Each has its own 50 Ω feed/CLC matching. With separate antennas the bands are **time-division multiplexed**, not simultaneous; the alternative is a single dual-band antenna through a duplexer (Espressif cites the LFD182G45DCHD481). The current two-feed 2.4 GHz path stays on ANT_2G through the BGS13SN8 SP3T. The new 5 GHz patch uses ANT_5G through a **second BGS13SN8 SP3T**, giving two orthogonal 5 GHz feed throws plus CAL. BGS13SN8 is specified over 0.1–6 GHz, so the same switch type can serve both bands; the two switches can share SEL1/SEL2 because the C5 ports are time-shared. No extra diplexer is used, and the two polarities of a band are selected sequentially—not received simultaneously.
- **Frequency coverage:** 2.412–2.484 GHz and **5.180–5.885 GHz**. ESP-SDR's C5 receive support includes 5 GHz, and the 27 December update reports raw receive I/Q up to 80 MS/s through an undocumented capture engine. ESP-SDR is receive-focused and open; there is no open multi-node coherent C5 transmit/phase-reference stack comparable to the C3 ESPARGOS work. Standard 802.11 transmit for CSI is a separate firmware/bench question. The new path is recorded, with its limits and testing gates, in [A17](A17-ringlab-iq-software-backlog.md).
- **Bandwidth:** 802.11n supports 20/40 MHz; 802.11ax is **20 MHz only**. Native CSI should therefore be planned channel-by-channel, with 5.8 GHz 20/40 MHz experiments rather than assuming a seamless 5 GHz sweep.
- **Package and I/O:** C5 is 6 × 6 mm. HF4 is LGA48; HR2/HR8 are QFN48 with a centre ground pad (pin 49). The C5 series has 29 GPIOs and six 12-bit ADC1 channels. Under the normal memory-pin allocation, HF4 exposes **22** usable GPIOs and HR8/NF8R2LA expose **21**: GPIO16–18 and GPIO20–22 are the flash bus, with VDD_SPI/GPIO19 also committed to memory. HF4 keeps GPIO15 because it has only the in-package flash; HR8 spends GPIO15 on its in-package PSRAM *and* still needs the external flash bus. The A12 and A16 footprints and pin maps must therefore be redone for either package; the historical C3 board is not reused.
- **Changeover cost:** the supplied SAWAIZ cost used ESP32-C3FH4 at $1.75. LCSC showed ESP32-C5HF4-V1.2 (C54951939) at roughly **$3.36 at 10+ and $3.02 at 30+** on 27 December 2026. This is a planning price, not a quote.

### ESP32-C5 memory variants

The A12 baseline used **ESP32-C5HF4-V1.2**. It has 4 MB in-package flash and no PSRAM. The similar-looking **C5HR8** is not “HF4 plus PSRAM”: `R8` means 8 MB in-package PSRAM and **no flash**. It therefore needs an external Quad-SPI flash on the GPIO16–22/VDD_SPI group. The user selected the **HR8 + 16 MB external flash** configuration for the successor A16 build. The [ESP32-C5 datasheet v1.5](https://documentation.espressif.com/esp32-c5_datasheet_en.pdf), Table 1-1, gives:

| Part | In-package flash | In-package PSRAM | Ambient | Package | Usable GPIOs* |
|---|---:|---:|---:|---|---:|
| ESP32-C5HF4 (A12) | 4 MB QSPI | — | −40…105 °C | LGA48 | 22 |
| ESP32-C5HR2 | — | 2 MB QSPI | −40…105 °C | QFN48 | 21 |
| **ESP32-C5HR8** (A16 selected) | **—** | **8 MB QSPI** | −40…105 °C | QFN48 | 21 |
| ESP32-C5NF8R2LA | 8 MB QSPI | 2 MB QSPI | −40…85 °C | LGA48 | 21 |

\* Default flash/PSRAM pin allocation, excluding the memory bus and VDD_SPI. The memory interface is Quad SPI, not Octal; PSRAM is specified to 80 MHz. HF4 exposes GPIO15 because its flash is already in-package. HR8 uses GPIO15 for its in-package PSRAM and must also bring out the external flash bus. NF8R2LA has both memories in-package but is normal-temperature and listed as not yet in mass production in datasheet v1.5. Antenna pin numbers are unchanged (ANT_2G 42, ANT_5G 48), but QFN48 and LGA48 do not share a footprint.

For the present SAWAIZ use, the standard open [ESP-SDR firmware](https://github.com/ESPARGOS/esp-sdr) lists a **2 MB minimum flash** and C5HF4 4 MB/no-PSRAM hardware was used for the [4/8 MS/s continuous-capture tests](https://github.com/ESPARGOS/esp-sdr/pull/24). The tomography acquisition is CSI/stepped-tone data (tens of kB per node per scan), not a continuous raw-IQ stream. An 8 MB PSRAM does not make 80 MS/s × 32-bit raw IQ streamable: it holds about 25 ms of that stream, and the 80 MHz Quad interface cannot sustain the 2.56 Gbit/s sample rate. It does add memory for decimated bursts, on-node processing, larger stacks and firmware/OTA. A16 takes that headroom and the external flash:

| C5HR8 external QIO flash | Part | A16 16-node ring planning range |
|---:|---|---:|
| 8 MB | GD25Q64ESIG | $141.75–156.89 |
| **16 MB (selected)** | **GD25Q128ESIG** | **$148.07–164.06** |
| 32 MB | W25Q256JVFIQ | $181.48–199.76 |

The selected 16 MB choice costs about $17.49–19.41 more per 16-node ring than the HF4 60/64 baseline. C5 external flash maximum is 32 MB; 16 MB is the recommended balance. The C5HR8 adds a new QFN48 footprint, an external SOIC/SOP flash and reduces usable GPIOs by one (21 vs 22). [A16](A16-ideal-c5-unit.md) carries the selected part, pin/package caveat, cost range and CAD envelope.

## 2. Desktop geometry

| Property | C5 desktop | Previous C3 64-node one-ring |
|---|---:|---:|
| Modules / ring | **16** | 64 |
| Rings | **1** | 1 |
| Ring diameter, module centres | **307.55 mm** | 1,221.33 mm |
| Module / PCB / 2.4 GHz patch | 60 / 56 / 31.1 mm hex | same |
| Future row pitch | 51.9615 mm | same |
| Elevation resolution | none | none |
| Horizontal PSF, 2.4 GHz | **33.1 mm** | 32.1 mm |
| Horizontal PSF, 5.8 GHz | **13.9 mm** | not modelled |
| Magnetometers / axes | **16 / 48** | 64 / 192 |

The 16-node 307.55 mm ring is the desktop size. It uses the existing 60 mm module and therefore keeps the full magnetic front end. The 2.4 GHz horizontal PSF is 33.1 mm for 16 nodes at 80 MHz; the 5.8 GHz scalar model gives 13.9 mm over 5.725–5.875 GHz (and essentially the same at 20/40 MHz Wi-Fi channel bandwidths in this model). These are scalar horizontal FWHM figures only: a single ring has no elevation resolution, and the absolute resolution is not a two-target or full-wave measurement.

The 16-node ring is ~1.1λ between module centres at 5.8 GHz. In the scalar full-ring model the horizontal PSF remains ~13.9 mm; this should be treated as a modeled result, not proof against grating lobes or real array-pattern aliasing. A full-wave/array-factor check with the actual 5 GHz pattern remains necessary.

## 3. Where the 5 GHz antenna is added

The C5's dedicated 5 GHz port removes the need to combine 2.4 and 5 GHz on the existing feed switch. The current concept places a **separate, two-polarisation 5.8 GHz patch at the target-facing centre of the passive board**, in front of the existing 31.1 mm 2.4 GHz passive patch and inside the magnetic pickup loops. The radial order is therefore **5 GHz (13 mm) at the centre, 2.4 GHz (31.1 mm) larger around/behind it, then the pickup/TX loops (42.4–54 mm) to the 56 mm PCB edge**.

- **First-order size:** using the same 1.2906 mm FR4 hex-patch model, a 5.8 GHz hex patch is **12.97 mm across flats** (14.58 mm at 5.18 GHz). The CAD uses a 13.0 mm patch.
- **Rationale:** it is centred on the target-facing aperture, so it faces the same direction as the 2.4 GHz patch, fits inside the existing 31.1 mm aperture, and does not require a third antenna outside the ring. The 2.4 GHz passive patch is immediately behind it through the 1.6 mm passive board and may act as a reflector/ground, but that is **not assumed valid** until simulated and measured.
- **Feed:** the C5 `ANT_5G` pin (48) would need a 50 Ω 0201 CLC match and two 5 GHz feeds through/across the passive-board stack. The CAD does not route that coax/pogo feed, and no 5 GHz CAL network is designed. It also does not cut the clearance holes that a feed through the 2.4 GHz driven/passive copper would need. Offsetting the feeds to an edge launch or using short cables are alternatives; none is designed.
- **Two polarities:** the 5 GHz patch has two orthogonal slant-feed markers at radius ~3.3 mm and ±45°, matching the 2.4 GHz two-feed idea scaled to the 13 mm patch. A second BGS13SN8 SP3T selects feed A, feed B or CAL. Since the C5 is 1T1R, the two polarisations are sequential; a full 2×2 polarization set takes four feed settings. The exact feed radius, matching and cross-polar isolation are first-order/unvalidated.
- **Coexistence:** the 5 GHz patch and its feed can change the 2.4 GHz match and radiation pattern. The existing BGS13SN8 path must be re-modelled with the 5 GHz structure present. No dual-band S11/S21 or pattern result exists.
- **Stacked, not a single-plane annulus:** the 2.4 GHz patch is directly behind the 5 GHz patch through the 1.6 mm passive board. It is larger in projection and lies before the loops, but it is not a planar ring with a central hole. A same-plane annular 2.4 GHz design would be a new antenna/feed problem and would lose the already-optimised 31.1 mm stack; it is not what this CAD shows.
- **Bandwidth:** the 13 mm patch is sized for the 5.8 GHz band. Covering the whole 5.180–5.885 GHz range needs a broadband or multi-resonant element, which is not claimed.

Alternative placements considered:

| Option | Assessment |
|---|---|
| 5.8 GHz patch in the 12.45 mm PCB annulus | First-order patch is ~13 mm across flats; a 12 mm patch only fits without meaningful clearance. Not selected for the current stack. |
| Small 5 GHz IFA/meander on the inward annulus | Could fit, but needs a ground cut-out and has a broader/less directed pattern; not selected. |
| A separate 5 GHz patch on an edge/daughter board | More isolation and easier feed, but occupies aperture and adds a board/cable; not selected. |
| One dual-band antenna through a duplexer | Fewer antennas but requires a new dual-band aperture; not selected. |
| Rear/outward-facing 5 GHz antenna | Would not illuminate the ring interior in the current inward-facing geometry; not selected. |

## 4. Magnetic front end and power

The full SAWAIZ magnetic front end is retained on all 16 nodes: MMC5983MA 3-axis magnetometer, three-turn TX coil, one-turn/five-turn pickup loops and H-bridge envelope. This gives 16 magnetometers / **48 axes**, 16 H-bridges and 16 coil/pickup sets. The 5 GHz patch sits centrally inside the pickup loops; the copper coil geometry and its interaction with the new patch are not modelled.

At 100 mA per node all 16 coil currents would be 1.6 A / 8 W at 5 V before electronics and losses, smaller than the 64-node burden but still a hub/power specification issue. The A11 pin/ADC, current-limit, amplifier and sensitivity gates all remain; the C5's six ADC1 channels may help but require a new pin map and board layout.

## 5. Timing and data

Using the A8 100–500 TX slots/s envelope, with no switching/calibration/feed-settling/backhaul:

| Acquisition | One polarisation | Two feeds at both ends (4 polarisation combinations) |
|---|---:|---:|
| One WiFi channel, 16 TX slots | 0.032–0.16 s | 0.128–0.64 s |
| 4 × HT20, 16 TX slots per channel | 0.128–0.64 s | 0.512–2.56 s |

At 64 bins, 4 bytes/complex, 10 scans/s, the 16-node ring has 15 other nodes per receiver:

- per node: 15,360 B/scan = **1.2288 Mbit/s** at 10 scans/s;
- aggregate: 245,760 B/scan = **19.66 Mbit/s** at 10 scans/s.

A native 114-tone HT40 ring at complex32 and four polarisations is 0.876 MB per scan. The C5 USB path is USB Full-Speed Serial/JTAG; actual throughput and the raw-I/Q capture path still need bench verification on SAWAIZ hardware. The upstream C5 raw-I/Q reports and phase-kit are in [A17](A17-ringlab-iq-software-backlog.md).

## 6. Cost planning

The supplied per-node SAWAIZ BOM is $6.588/node at C3 price. Replacing its $1.75 C3 line with C5 HF4 and adding a second $0.30-class SP3T gives:

- **16 nodes: about $130.59–$136.01** depending on the C5 price tier, before the extra 5 GHz match/feed and any extra PCB layers.
- Sensor + magnetometer passives are $1.60/node, or $25.60 for 16 nodes. The bridge plus passives are $0.098/node.
- Hubs, cables, shipping, taxes, labour, optional amplifiers, 5 GHz feed hardware and extra PCB layers are not itemised. This is a planning snapshot, not a quote.

The C5 upgrade plus the second SP3T adds roughly $25–31 to the 16-node ring over the supplied C3 baseline, before 5 GHz feed hardware. The C5's larger package and extra RF matching may require more board area than the historical A1b layout.

## 7. Gates before this desktop can be built

1. **C5 board and pin map:** re-lay the 56 mm board for the 6 × 6 mm C5, ANT_2G/ANT_5G matching, two BGS13SN8 paths (shared SEL lines), magnetometer/I²C, bridge control and pickup-loop ADC1 inputs. Confirm exact C5HF4 exposed GPIOs.
2. **5 GHz patch/feed design:** model and measure the 13 mm dual-feed 5.8 GHz patch with the 2.4 GHz stack and coils present; design both feeds and CAL plus the feed across the passive stack and prove 2.4 GHz coexistence. If it fails, fall back to a compact 5 GHz-only tile or an edge antenna.
3. **RF/biological calibration:** the scalar horizontal PSF at 5.8 GHz is ~13.9 mm, but grating lobes, finite patterns and tissue contrast need a full-wave/bench check. No 5 GHz openEMS run exists.
4. **Coherent C5 operation:** ESP-SDR C5 is receive-focused and has an upstream report of raw I/Q capture through an undocumented engine; it is not an open coherent multi-node transmit/reference stack. Phase continuity, calibration and TX need separate firmware/hardware validation, prioritised in [A17](A17-ringlab-iq-software-backlog.md). Standard WiFi CSI/TX is not a substitute until measured.
5. **Magnetic bring-up:** the A10/A11 one-node sensitivity, current-limit, ADC and magnetometer tests still apply.

The previous C3 64-node one-ring CAD/renders in [A11](A11-sawaiz-prototype.md) remain useful as a scale-up and comparison, but the selected desktop prototype is now this C5/5.8 GHz 16-node version.

Files: [C5 desktop SolidCraft](../../cad/SAWAIZ-C5-desktop.solidcraft) · [C5 module SolidCraft](../../cad/SAWAIZ-C5-module.solidcraft) · [CAD generator](../../cad/sawaiz_c5_desktop.py) · [render script](../../blender/sawaiz_c5_renders.py) · [full-ring render](../../renders/sawaiz_c5_desktop_ring.png) · [front module](../../renders/sawaiz_c5_module_front.png) · [rear module](../../renders/sawaiz_c5_module_rear.png) · [analytical summary](../../results/sawaiz_c5/summary.json).
