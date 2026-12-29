# A20 · ESP32-C5 RF-only tile

The [active board](../../cad/SAWAIZ-C5-60-HR8.kicad_pcb), [module](../../cad/SAWAIZ-C5-60-module.solidcraft), [desktop](../../cad/SAWAIZ-C5-60-desktop.solidcraft) and [stack](../../cad/SAWAIZ-C5-60-stack8.solidcraft) retain A19's RF dimensions. Both carrier windings, the bridge U4, magnetometer U3 and the winding clearance annotation are removed. A19 had no separate accelerometer. U5 and U6 keep their original designators. The copper rings are Wi-Fi radiators. The 44 mm ground image remains unchanged to preserve the antenna model. The outer carrier area is available for future experiments.

KiCad still reports [32 violations and 18 unconnected items](../../cad/sawaiz-c5-60-hr8-drc.txt). No schematic or ERC exists. Prior populated cost and power estimates include deleted hardware. The [bare board estimate](../manufacturing/A19-cost.md) assumes the same three board sizes. The simplified Blender views omit mechanical details. Use SolidCraft for housing dimensions.

## Optional sub-GHz converter fixture

Keep the ESP as the only controller and Wi-Fi modem. Use two C5s for a link. A wired pair of mixers can translate the complete packet down before the phantom and up afterward. This requires access to the conducted 2.4 GHz path before the antenna. A20 has no dedicated converter connector. Start on a shielded external fixture with C5 boards exposing RF ports. The converter is not populated on the tile.

```text
C5 TX → 2.4 GHz filter → adjustable pad → mixer 1 → sub-GHz filter → TX port
                                           ↑
                            common LO → buffered splitter
                                           ↓
C5 RX ← 2.4 GHz filter ← gain / pad   ← mixer 2 ← preselector / LNA ← RX port
```

Choose the TX difference and RX sum products. At a 2437 MHz center the LO is 2437 minus the desired frequency. Keep packet bandwidth within each filter passband. Step the LO for a sweep. A shared [ADF4351](https://www.analog.com/en/products/adf4351.html) covers these LO frequencies directly. The [LTC5562](https://www.analog.com/en/products/ltc5562.html) is a candidate for each direction. Design output matching and filtering for each direction and band using the [mixer datasheet](https://www.analog.com/media/en/technical-documentation/data-sheets/5562f.pdf). Verify compression and maximum RF input before connecting an ESP.

| Center MHz | Direct LO MHz | Pump MHz if doubled | RX image and unwanted TX sum MHz |
|---:|---:|---:|---:|
| 256 | 2181 | 1090.5 | 4618 |
| 512 | 1925 | 962.5 | 4362 |
| 650 | 1787 | 893.5 | 4224 |
| 915 | 1522 | 761 | 3959 |

For the harmonic option, pass a half-frequency oscillator through a doubler, select its second harmonic with a bandpass filter and buffer before splitting. Multiplying the weak received signal itself is nonlinear and distorts OFDM. Direct LO drive removes that doubler and one source of spurs. A sub-GHz radiator and matching network are required at each low-band port. First test 512 MHz with a calibrated attenuator replacing the antenna pair.

**Critical failure mode.** Direct 2.4 GHz leakage bypasses the experiment and can still decode as a valid packet. Use shielded compartments and repeat with both low-band ports terminated. Compare a through standard, added attenuation and a known delay, then a blank phantom and a changed phantom. Log uncorrected complex CSI, gain, channel, LO and reference. Reject the design if the measured change cannot be separated from leakage and repeat variability. Shared LO cancels an ideal static phase offset, but unequal delays, PLL noise and independent C5 packet phase remain. Preserve same-burst reference capture. Treat each band separately until measured phase stitching succeeds.

Run `.venv/bin/python em/hex60/converter_check.py` for the ideal three-tone conversion test and `.venv/bin/python checks_sawaiz_c5_60.py` for CAD checks. The conversion test assumes perfect filtering and synchronized clocks. It does not simulate component losses, noise, Wi-Fi decoding or tissue. Restrict initial tests to terminated shielded equipment. A translated Wi-Fi waveform needs separate spectrum compliance review before radiation.
