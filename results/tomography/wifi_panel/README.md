# Wi-Fi imaging with 100 sites

[Offline viewer](explore.html) · [Layouts](arrays.png) · [Combined Wi-Fi reconstructions](layouts.png) · [Prior comparison](compare.png) · [Summary](summary.csv) · [Individual runs](trials.csv)

## Scope and controls

The primary comparison uses the 20 candidate US-style non-DFS C5 channel centres from [the tile screen](../panel10/match.csv). These are channels 1–11, 36/40/44/48 and 149/153/157/161/165. No DFS, 6 GHz, 12 GHz or 60 GHz signals are included. The 24 GHz control stands alone. Confirm the region, firmware and radio channel mask before bench work.

All arrays have 100 sites. Each shot drives one element at 15 dBm, records 99 others and omits the diagonal. The four standard panels have identical 611.8 × 501.95 mm spans between extreme phase centres. This is a bounding box, so the spiral leaves empty corners. The randomized layout uses bounded jitter and refits the span. The spiral uses the golden angle and a square-root radial law. The sparse layout selects 100 out of 224 sites by 10,000 proposed exchanges. It minimizes RMS plus 0.1 times peak off-axis point-response power across 3,200 spatial frequencies without access to the human data. The separate [point test](point_check.csv) samples another 10,000 spatial frequencies. Its peaks are across the full sampled direction differences, not just one broadside cut. The two additional controls double both spans and keep site count and energy fixed.

Physical feasibility matters. Standard regular, randomized, sparse and spiral minimum centre distances are 64.4, 32.8, 24.3 and 41.5 mm. Only the original regular layout was designed around 64 mm hex housings. Doubling the randomized layout gives a 65.5 mm minimum, which still needs a hex collision and cable check. These CSV coordinates are electrical phase centres in metres.

## Method

Use the [previous model](../panel_human/README.md) for full assumptions. Five seeded diffuse human surfaces with relief are shared across layouts and tones. The 8 mm image grid is a single known depth. The target mask enters scoring only. All methods use 1 ms total illumination, about 31.6 µJ. Dwell per site and tone is 10 µs divided by the number of tones. Thermal noise amplitude grows with the square root of the tone count. This is an energy normalization, with no guarantee that the C5 can switch or capture in that time. Each channel is a tone, not a full Wi-Fi waveform. Direct leakage follows inverse distance with a 30 mm floor and −40 dB coupling at 64.4 mm. Residual blank drift is 0.3° RMS and 0.3% RMS. Phase error is 10° RMS per TX/RX chain. Both error sets are shared across frequency, with independent thermal noise. This assumes stable calibration during the scan. No clipping, motion, room multipath, tissue penetration, frequency-dependent body scattering or hardware delay drift is included.

After coherent spherical focusing within each channel, field amplitude is multiplied by frequency to compensate the assumed wavelength factor. Power fusion then averages squared magnitudes. Coherent fusion adds the complex fields before squaring and assumes ideal cross-channel referencing. A curved surface and a single flat focus plane can produce cancellation. No depth resolution is inferred from the gap between the bands.

| CSV method | Operation |
|---|---|
| chN, 24GHz | Single-tone controls at full dwell |
| low, high, all | Mean power across 11 low, 9 high or all 20 channels |
| coherent, highCoherent | Complex sum over 20 or 9 channels |
| balanced, weighted | 50% or 85% total high-band image weight, equal dwell per tone |
| two, high2, high4 | Channels 6 + 36, 36 + 165, or 36/40/44/48 |
| highBetter | 20 dB lower residual leakage in the nine-channel case |
| highFlat | Approximate off-axis spreading compensation |
| allMatch, highMatch | Apply isolated-tile simulated accepted power fraction to the echo amplitude for two identical ports. Leakage stays fixed. This sensitivity check omits embedded patterns and coupling. |

AUC measures how often an inside pixel outranks an outside pixel. It can reward a broad central blur. Contrast is the ratio of mean inside to outside power. Each image shows the same first trial at 20 dB relative to its own 99.95th percentile. Scores pool five paired realizations of one pose. Small differences should not decide a layout. Independent centered point widths are recorded only for individual tones.

## Reproduction

Run from the repository root using the existing NumPy, SciPy, Pillow and Matplotlib environment.

```sh
.venv/bin/python tomography/wifi_layouts.py
VECLIB_MAXIMUM_THREADS=1 .venv/bin/python tomography/wifi_human.py
.venv/bin/python tomography/wifi_report.py
.venv/bin/python tomography/wifi_check.py
```

The report validates 18 regular-panel scores against the previous results. The check compares the previous cached baseline power maps when available. The viewer and intermediate power arrays are generated locally.
