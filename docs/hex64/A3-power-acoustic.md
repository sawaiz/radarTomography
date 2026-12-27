# A3 — power option, IMU and acoustic sensing

> **Status note:** The selected C5 16-node desktop CAD retains a USB-C receptacle envelope per module and adds a magnetic front end. The C3 64-node one-ring is the scale-up; A1b is historical. The hub/backplane power recommendation is the lower-cost production direction and remains open; the magnetic coil adds up to 1.6 A / 8 W at 5 V for 16 nodes (6.4 A / 32 W for 64) if all coils run continuously at 100 mA. Do not put a pouch or 18650 on every node; the QMA6100P/OLED/hub-only and acoustic-spacing conclusions still apply. See [A12](A12-c5-desktop.md), [A11](A11-sawaiz-prototype.md), [A1b-cad-renders.md](A1b-cad-renders.md) and [A4-usb-c.md](A4-usb-c.md).

## Power decision

- **Base module: USB/backplane only (5 V from the ring hub).** No JST, pouch cell, charger or boost per node. This is the cheapest and most reliable option: it removes ~1,200 cells, ~1,200 connectors, charger ICs, protection and battery-management failure modes.
- **Battery option at the ring hub, not the module:** one 1S pouch cell (or 2 × 18650) through a **JST PH 2-pin** connector; USB-C on the hub for 5 V, charging and data. For 1S use a TP4056-class charger; a 5 V boost/buck must be sized for the ring, not the 2 A MT3608.
- **Per-node pouch option if truly untethered:** JST PH 2-pin + small 1S LiPo + a local charger and buck-boost/3.3 V regulator. This is feasible but costs several dollars per node, adds mass, and still needs the phase reference/clock distribution. A battery per node does not make the array wireless-coherent by itself.
- 18650 holders do not fit in the 52 mm hex; if used, mount them on the hub/backplane (radially outward) or behind the module.

LCSC candidates (approximate, stock snapshot; verify before order):

| Item | LCSC | Price | Notes |
|---|---|---:|---|
| JST PH 2-pin, SMD, right-angle | C295747 (S2B-PH-SM4-TB) | ~$0.13–0.19 | 150+ / 1000+ tiers |
| TP4056 1S charger | C382139 | ~$0.07–0.10 | stock ~21k |
| MT3608 boost | C84817 | ~$0.04–0.05 | 2 A max; not enough for a 48-node ring at peak |
| 18650 holder, single, horizontal SMT | C2988620 | ~$1.25–1.43 | if 18650 chosen |
| 3.7 V LiPo pouch | local distributor | ~$3–6 | shipping restrictions; source locally, verify protection |
| QMA6100P 3-axis accelerometer | C2887190 | ~$0.27 @1k | stock ~20k; enough for tilt/vibration |
| QMI8658A 6-axis IMU | C3021082 | ~$1.01 @1k | gyro adds orientation tracking |
| LSM6DS3TR-C 6-axis IMU | C967633 | ~$0.79 @1k | stock ~7.6k |
| ICS-43434 I2S MEMS mic | C5656610 | ~$2.82 @1k | I2S; verify stock |
| SPH0641LU4H-1 PDM MEMS mic | JLC part list | ~$1.99 | PDM; ~1,076 in stock |
| 40 kHz ultrasonic piezo pair | C242176 | ~$1.22 @1k | 10×7 mm open type; Tx + Rx |
| MPU-6050 | C24112 | ~$12–21 | avoid; expensive genuine part |

## Acoustic array: what one mic per node can do

The RF ring spacing is set for 2.4 GHz (52 mm module, ~λ/2). For airborne acoustics the same spacing is **λ/2 at about 3.3 kHz** (c/2d = 343/(2×0.052)). With one mic per node:

- Below ~3.3 kHz the 52 mm ring is a properly sampled sparse circular array, good for sound-source localization / low-frequency acoustic imaging.
- Above ~3.3 kHz the ring is **spatially aliased** (grating lobes/ambiguity); at 20 kHz the spacing is ~6λ.
- At 40 kHz ultrasound the spacing is ~6λ and ordinary audio MEMS mics are not the right transducer. Use piezo ultrasonic transducers (C242176) or dedicated ultrasonic MEMS, and a denser acoustic array.
- A 48×25 layer ring gives 1,200 mics only if every node is fitted; that is an expensive, sparse low-frequency array, not a 40 kHz imaging sonar.

For high-frequency audio or ultrasound you need **several mics per module** (e.g. 4–8 at ~8–15 mm spacing for audio), which means more parts per node and acoustic ports in the housing. A dedicated acoustic ring/module is cleaner than reusing the RF patch/housing. For 40 kHz the half-wavelength is ~4.3 mm, so a dense ultrasonic array needs a different tile.

## Sonar needs a transmitter

A MEMS mic is receive-only. An active sonar needs an acoustic transmitter: a piezo transducer driven by an oscillator/PWM and a transistor, or a small speaker for audio-band work. The ESP32-C3 has no DAC (use LEDC PWM/PDM or an external oscillator). A 40 kHz piezo pair (C242176) is the cheap option; the ESP32 can generate the 40 kHz square wave via LEDC and drive the piezo through a transistor. Passive sonar (listening only) needs no transmitter.

## Synchronization and data

- Audio sampling across nodes must be phase-coherent: distribute the I2S bit-clock/word-select or PDM clock from the hub (or derive from the shared reference). The ESP32-C3 has one I2S peripheral; one mic per node is easy, more mics need PDM/TDM or a different front end.
- `I2S/PDM` (2–3 pins) + IMU I²C (2 pins) + BGS13SN8 control (2 pins) must fit the C3FH4 pin budget; check the current pin map before committing.
- Data: one 48 kHz 16-bit mic per node is ~96 kB/s; 48 nodes = ~4.6 MB/s per ring, 1,200 nodes = ~115 MB/s. Do not stream continuously; record short sonar bursts on-node (ESP32 SRAM is limited) and use the 10-minute backhaul slots, or process on-node.
- The IMU is useful for tilt/orientation, vibration and array calibration, not absolute position. A 3-axis accelerometer is enough for gravity/tilt; a 6-axis adds gyro orientation tracking.

## Recommendation

1. Build the first RF modules **USB/backplane power only**; add a JST PH + pouch option on the ring hub, not every module.
2. Add optional/DNP footprints for a QMA6100P accelerometer and one I2S MEMS mic (or PDM SPH0641LU4H-1) per node for a low-frequency acoustic experiment; test on one ring/layer first.
3. Do not expect 40 kHz sonar from one audio MEMS mic per 52 mm node. For ultrasonic work use piezo transducers (C242176) and a denser acoustic tile; for audio-band beamforming use multiple mics per module.
4. If sonar is a serious second product, design a dedicated acoustic front end/module rather than compromising the RF stack and housing.

## OLED display: hub only

- **Per-node OLED is not sensible for 1,200 modules.** A 0.91" I2C OLED is ~$1.66 @30+ / ~$1.41 @500 (HS91L02W2C01, LCSC C5248081); 1,200 of them are ~$1.7k–2k in displays alone, plus 1,200 glass/fragile parts, housing windows, power (roughly 10–20 mA each if on), I2C/pin use and light/EMI. The modules face the target inside the ring; displays are not useful during imaging.
- **One OLED on the master/ring hub is sensible** for status: ring ID, node count, coherent-lock/REF state, link/slot, temperature, battery/USB power, error codes. Cost/power are negligible at the hub. Use a 4-pin I2C module on the hub's I2C bus with a 3.3 V supply.
- LCSC options: **HS91L02W2C01** (0.91", 128×32, SSD1306, I2C, C5248081) ~$1.66 @30+ / ~$1.41 @500; **HS13L03W2C01** (1.3", 128×64, SH1106, I2C, C7465997) ~$3.03 @500 / ~$4.59 @1. Avoid the DFRobot 0.96" module (C17182713, ~$15+) for this.
- If a per-module display is wanted for bring-up, add an **optional/DNP 4-pin I2C OLED header** or test points on a few dev modules; do not populate it on the full array. Use the hub OLED or the host UI for production status.
- The hub OLED can share the hub's I2C bus (SSD1306 address 0x3C) and should be powered down/slept when idle; add a 4-pin header/footprint, not a soldered display, so it can be omitted.
