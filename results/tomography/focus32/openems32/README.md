# Native 32 × 8 one-transmitter torso check

These are the completed low-band native openEMS results copied from Chimera's
`C:/Users/sawaiz/radarTomography/chest32_native` run. They are
**one transmitter of a proposed 256-source sweep**, not a complete native
scattering matrix and not a full A16 antenna simulation.

## What is present

| Source file | Contents |
|---|---|
| `torso.npz` | Low-band torso result for device 128, H-polarized source; 255 receiver H/V complex responses at 2.400–2.480 GHz, plus time-domain receiver fields |
| `empty.npz` | Matching empty-bore reference for the same source and receivers |
| `timing_high_128H_torso.npz` | High-band timing sample only; 65 time samples, no empty reference |
| `benchmark.log`, `low_128H_*.log`, `timing_high_128H_torso.log` | Chimera run and solver logs |
| `low_128H_*_geometry.xml`, `timing_high_128H_torso_geometry.xml` | Exact openEMS geometry XML for audit/regeneration |
| `receivers.png` | One-transmitter receiver-field figure at 2.44 GHz |
| `readings.csv` | Per-receiver complex loaded/empty fields and dB levels at all five low-band tones |
| `summary.json` | Machine-readable provenance, convergence and result summary |

The geometry is the 32 × 8 array: 32 positions around each of eight rows at
55.772 mm spacing, odd rows offset by half a slot. This folder holds only one
of the 256 transmitter columns, `tx=128`, H source.

## Low-band result

At the center low-band tone, 2.44 GHz:

- 255 receivers have nonzero field data.
- Relative complex field change over all 255 receivers:
  **0.3067**.
- Combined |H,V| field levels relative to the empty-pair RMS:
  - empty bore: −13.65 to +13.96 dB, median −6.75 dB
  - thorax: −27.81 to +14.53 dB, median −7.94 dB
  - complex difference: −30.89 to −3.01 dB, median −12.15 dB
- The opposite receiver is about 9.3 dB weaker with the torso than empty,
  while the field difference there is still only about −3.2 dB relative to
  empty RMS. The strongest row/column shadowing is therefore not simply the
  largest complex difference; phase matters.

The figure is a receiver-field check from an **ideal H-polarized field source**.
It is not a simulation of the A16 openEMS ring, patch, ground, feed, switch,
coil or housing. The empty and loaded runs used the same source and grid.

## Convergence and timing

| Case | Grid | Cells | Steps | Final energy | Wall time |
|---|---:|---:|---:|---:|---:|
| Low-band torso | 159×143×135 | 3,069,495 | 616 | about −34.5 dB | 194.45 s |
| Low-band empty | 159×143×135 | 3,069,495 | 632 | about −35.8 dB | 70.11 s |
| High-band torso timing | 273×237×239 | 15,463,539 | **256 (limit)** | about −6 dB at step 248 | 662.21 s |

The low-band pair is usable. The high-band run is **not**: openEMS requested a
496-step pulse, cut the excitation to the 256-step limit, warned that the run
was shorter than three excitation lengths, and stopped far short of the
−30 dB criterion. Its 82.93 s of FDTD time is useful for throughput
estimates (47.73 MCells/s) but not for high-band field or imaging claims. The
high-band operator build took about 579 s, which dominates its 11-minute
wall time.

## Reproduce the displayed model

The report uses only the converged low-band torso/empty files:

```sh
.venv/bin/python em/torso32/report.py
.venv/bin/python em/torso32/check_native.py
```

It rewrites `receivers.png`, `readings.csv` and `summary.json`. The source
benchmark on Chimera was:

```text
python benchmark.py
```

which ran the low-band torso, low-band empty reference and high-band timing
sample in that order.

## Scope

- One transmitter, not the complete 256-column native sweep.
- Ideal field source, not an antenna/PCB model.
- This does not replace the pattern-and-ray sweep in
  [the fast synthetic torso model](../README.md); direct numerical comparison
  would mix different source models.
- Rebuilding the synthetic sweep data and its viewers is separate from this
  native check and does not use these native fields as input.
