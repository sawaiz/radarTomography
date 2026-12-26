# Design decisions

| Iteration | Main decision | Reason to move on | Records |
|---|---|---|---|
| Mag60 A–C | Start with individual radios, then explore reference distribution and a pilot | Oscillator drift, packet phase and path phase are different errors | [Mechanical and radio archives](../../RingLab/history/) |
| Mag60 D | Passive circular patch and single coax | Cable loss enters calibration, but a common instrument can measure phase | [Passive KiCad source and manufacturing preview](../../RingLab/hardware/Mag60D/Passive/) |
| VNA32 A | Switched coherent source, four detector banks, three LO phases | Low parts count and slow scans, needs monitor calibration | [Design archive](../../RingLab/hardware/VNA32.zip), [schedules](../../RingLab/hardware/VNA32/), [reference notes](../../RingLab/README.md) |
| C3 redesign | Four dual-feed disks per module, no same-radio measurements, USB per module | Combine vertical diversity with simpler wiring. Coherence must be proved | [Handoff](../../ringlab_export/README.md), [historical budget](../../ringlab_export/purchasing.md) |
| P0 | 32 active boards, 800 mm ring, 32 mm disk, 5.4 mm offset, rear USB-C recess | 71 MHz mesh-dependent resonance shift and poor band-edge match | [P0 report](P0.md), [frozen files](https://github.com/sawaiz/radarTomography/tree/ringlab-p0) |

## What carries forward

The original 609.19 mm aperture used 32 single ports and included reflections. Its translated point widths and counts are not interchangeable with the active design. The current ring has 256 feed choices but 32 radios. Same-radio terms are excluded even for different disks. Only ports on different boards contribute. The simulated 81 frequencies have yet to be demonstrated on the hardware.

The ring travels as a unit. Independent cross-height pairs come from the four disks on each board within a single pose. Successive poses cannot create arbitrary pairs between two different translations. Opposite directions are useful calibration checks and may improve noise averaging. Reciprocity limits the independent information they add.

The inexpensive reflective SP8T was retained. A stable leakage matrix can be measured. No digital calibration can restore information lost to saturation or arbitrary phase resets. A 2.8 V common rail was rejected because it is below the C3 supply minimum and above the switch control-high specification. The 3.3 V rail and divider values are documented in the [P0 electrical notes](P0.md).

Original prototype folders are historical records. Keep obsolete manufacturing previews separate from the current board. The prior archives contain preliminary estimates, not purchase orders or measured performance.
