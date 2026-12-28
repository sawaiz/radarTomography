# 64 × 32 full-body planning estimate

**Status:** planning arithmetic and an illustrative concept render. No 64 × 32
electromagnetic model, reconstruction, measurement, apparatus or scan exists.
The 2,048-node array is not a hardware design.

The estimate scales the working A16 geometry (64.4 mm housing pitch, 16.37 mm
inward reach, 13.6 mm housing depth) to 64 nodes per ring and 32 rows:

| Quantity | Value |
|---|---:|
| Nodes / H+V ports | 2,048 / 4,096 |
| Front clear diameter | 1,312.473 mm |
| Module-centre diameter | 1,345.213 mm |
| Outer housing diameter | 1,372.413 mm |
| Outer envelope height | 1,803.296 mm |
| Ordered links per tone (four H/V paths) | 16,769,024 |
| Ordered complex data, 12 tones | 201,228,288 readings / 1.610 GB complex64 |
| Native low-band FDTD (H-only, torso + empty, cell-scaled) | ≈1,245.5 h for 2,048 transmitters |

The fast 12-tone torso forward estimate is 57.6 s by N² scaling, but the
1.61 GB ordered array per tone set would not necessarily fit the local 8 GB
host. The high-band 256-step timing run is invalid and gives only a 2.97 h
per-torso lower-bound scaling. Scan-slot times are 3.28–16.38 min (12 tones)
or 44.24–221.18 min (162 tones) at 500–100 slots/s, excluding calibration,
retunes, communications and motion.

The 600 × 360 × 1,800 mm ellipsoidal body approximation has 303,537 voxels at
10 mm and 2,442,165 at 5 mm; display is cheap compared with producing and
inverting the fields. The illustrative 1600 × 2000 Cycles render took 57.2 s
internal / 60 s wall on the local M3 Metal GPU at 64 samples. It is labelled as
a concept and is not a scan.

Files:

- [Summary JSON](summary.json)
- [Geometry drawing](../../renders/sawaiz_fullbody_64x32_geometry.png)
- [Concept poster](../../renders/sawaiz_fullbody_64x32_concept.png)
- [Estimator](../../sawaiz_fullbody_estimate.py)
- [Blender scene](../../blender/sawaiz_fullbody_renders.py)
- [Poster captioner](../../blender/caption_fullbody.py)
- [Full design note](../../docs/hex64/A19-working-a16-and-fullbody.md)

Reproduce and check:

```sh
.venv/bin/python sawaiz_fullbody_estimate.py
blender -b -P blender/sawaiz_fullbody_renders.py -- /tmp/sawaiz_fullbody_64x32_raw.png
.venv/bin/python blender/caption_fullbody.py /tmp/sawaiz_fullbody_64x32_raw.png renders/sawaiz_fullbody_64x32_concept.png
.venv/bin/python checks_sawaiz_fullbody.py
```
