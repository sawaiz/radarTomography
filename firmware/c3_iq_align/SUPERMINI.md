# Four Super Minis • red C3 antenna

The supplied photos show a black ESP32 C3 Super Mini board with a red and white ceramic package marked C3 opposite USB-C. The body looks roughly 6 × 2 mm against the pad pitch. No supplier part number or matching network value is established. With the component side up, +X runs from USB to the antenna, +Y toward GPIO0 and +Z out of the component side. Keep the red end clear of the laptop, metal brackets and other boards. Label boards and cables A through D and keep them paired.

[Angular sensitivity plot](../../results/tomography/replay/pattern.png) · [Simulation table](../../results/tomography/replay/supermini.csv) · [Model](../../em/replay/supermini.py)

The model brackets two possible current directions. An ideal 6 mm Y-directed or 2 mm X-directed electric source sits near a 19 × 18 mm metal ground and USB shell. The lead case adds a 48 mm straight conducting shield. The solver samples transverse electric power at two radii with distance compensation. It omits the ceramic internals, detailed PCB dielectric and copper, matching circuit, connector contacts, laptop and room. Normalized cuts at 140 and 200 mm are estimates. They cannot establish gain, exact polarization, feed match, radiation efficiency, phase center or absolute sensitivity. Keep actual measurements separate from this model. See [Würth ANP057](https://www.we-online.com/components/media/o139357v410%20ANP057a_WE-MCA%20Multilayer%20Chip%20Antenna%20Placement%20%26%20Matching_EN.pdf) for layout sensitivity and [SuperMini board testing](https://peterneufeld.wordpress.com/2025/03/04/esp32-c3-supermini-antenna-modification/) for practical context.

## Starting orientation

Start a two-board sanity check with both component sides up, parallel board axes, and the line between antennas roughly 45° to the USB-to-antenna axis. Then try 0°, 90° and 135° while keeping centers and cables fixed. The diagonal avoids both hypothetical source-axis nulls. The simulated along-chip case gives about −26 dB at +Y versus −0.6 dB at +X at 2412 MHz without a lead. The along-board case swaps the weak direction, with −31 dB at +X. The modeled shield can change the lobes considerably. Use the actual sweep to select the mounting angle.

Rust ems ran a free source and four board variants on Chimera for 3,600 steps each. The 2412 MHz free-source power pattern correlates 0.998 with the ideal short-dipole pattern. The four variant power maps correlate 0.984–0.999 between radii. These checks cover model consistency only. The table contains 10° azimuth and elevation samples at 2412, 2437 and 2462 MHz, normalized independently per model, radius and frequency. The logged fields stop at 6.82 ns. Mesh pitch increases from 1 to 6 mm. End-of-run energy in the solver logs is around −71 dB, above the requested −140 dB stopping criterion.

## First four-board run

Use the existing c3-rotate image and [flashing instructions](ROTATION.md) on all four. Keep the stock CPU clock, one fixed antenna per board, channel 1 at 2412 MHz and 40 MS/s. This hardware test cannot directly exercise the 915 MHz simulation. No hardware was flashed during development.

1. With the boards stationary, connect four data cables. Record the USB port to physical board mapping. Keep hands away during each acquisition.
2. Run the following in the repository root with the four actual port names in A–D order. Use a fresh output path each time.

```sh
python firmware/c3_iq_align/pull_c3_bench.py --list-ports
python firmware/c3_iq_align/rotate_c3.py --ports PORT_A PORT_B PORT_C PORT_D \
  --rate-msps 40 --gain 42 --rounds 10 --output build/four/empty-1
```

3. Inspect session.json for 40 valid slots and 120 CRC-checked IQ files. Each sender has three observers. Every pair must pass the shared-payload check. relative_to_first reports both other receivers relative to the first in the slot. The legacy repeatability summary covers only the first pair. If captures clip or fail, fix the geometry or gain and restart the entire series.
4. Repeat empty, object, empty. Compare changes to empty-to-empty variation on all 12 directed links. A restart can randomize carrier phase, so establish repeatability before using phase across slots. The four-board setup tests radio stability and relative patterns. It cannot reproduce the simulated 256-site aperture.

## Relative angular sweep

Center the red component on a nonmetallic turntable. For board A at zero yaw, position B, C and D at azimuths 0°, 120° and 240° respectively, at equal height and equal distance (start at 1 m). Use the same orientation of each fixed board relative to its line of sight. Hold the USB cable routing constant in the rotating frame. Record results with the intended cable arrangement. For another board under test, place the remaining three in alphabetical order at these bearings.

Rotate the center board about +Z from 0° through 345° in 15° steps. Positive yaw turns +X toward +Y. Repeat the four-port command at each orientation with output folders build/four/A/000, build/four/A/015 and so on. Take at least three valid turns per sender, preferably ten. Then run

```sh
python firmware/c3_iq_align/supermini_pattern.py build/four/A --dut A
```

The generated pattern.csv contains separate peak-normalized transmit and receive cuts. For receive, the other two fixed observers estimate common TX variation. The script removes each station's median level before taking the median across stations. station_range_dB measures disagreement across the three estimates. Repeat with a second fixture position to expose room multipath. A large disagreement or a moving null calls for another measurement. This is a relative installed link test with polarization mismatch and reflections. A full measured sphere would require elevation sweeps and controlled polarization.
