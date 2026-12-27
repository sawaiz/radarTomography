# Screen first, solve the finalists

The default path is a fast equation sweep followed by independent full-wave tests. The original exhaustive scripts remain available to reproduce the earlier plan. Do not start qualify.py just to evaluate a dimension change.

1. Run `python screen.py`. It reads the stored 32 mm / 5.4 mm reference columns on two lateral grids and writes [the fit](../results/design/fit.csv), [the ranked sweep](../results/design/candidates.csv) and [a material sensitivity check](../results/design/tolerance.csv).
2. Inspect both band edges. Select the least negative reflection peak in each case as the score to minimize, so a deep narrow null cannot hide a poor edge. Break ties with average reflected power. Check geometric clearance, feed routing and stackup before committing to a long solve.
3. Re-evaluate the selected geometry on independent openEMS grids. Keep corresponding diameter, feed and reference plane identical across refinements. Record numerical disagreement. Check both polarizations, then all eight board ports before using the model for switched loads.

![Model surface and predicted in-band response](../results/design/screen.png)

## Model and limits

For radius a and substrate spacing h, the [circular patch cavity model](https://rf-opto.etti.tuiasi.ro/docs/files/Antenna%20Theory_Wiley_2nd%20-%20BALANIS_cap14.pdf#page=34) gives

```text
a_eff = a sqrt(1 + 2 h / (π a εr) × [ln(π a / (2 h)) + 1.7726])
f_TM11 = 1.84118 c / (2 π a_eff sqrt(εr))
```

Set h to 1.2906 mm for the example L1–L3 distance and use εr = 4.3 as a trial. The raw equation gives a 33.82 mm disk at 2.44 GHz. The [transmission-line fringing approximation](https://www.ece.mcmaster.ca/faculty/nikolova/antenna_dload/current_lectures/L21_Mstrip2.pdf#page=2) gives about 29.57 mm per side for a square on this stack. The latter is a starting dimension only. The circular fit cannot rank a square, slot or stacked radiator.

Near resonance, fit the simulated complex S11 over ±129 MHz about each minimum. The parameters are modal frequency f₀, quality factor Q, modal resistance R, series inductance L and series resistance Rs.

```text
Z = Rs + j 2π f L + R / [1 + j Q (f/f₀ − f₀/f)]
S11 = (Z − 50) / (Z + 50)
```

Shift f₀ by the ratio of cavity predictions. Scale R by the ratio of squared [TM11 modal overlaps](https://www.ijert.org/research/dielectric-superstrate-thickness-variationon-the-characteristics-of-circular-patch-antenna-IJERTV2IS90882.pdf#page=3), J₁(1.84118 r/a_eff)², at radial offset r. Hold Q, L and Rs fixed. These extrapolations assume similar losses and launches. Test them against withheld cases. The fitted Q near 30 limits simultaneous match at both band edges. The fit residual measures agreement at the reference geometry, not predictive accuracy elsewhere.

Use [the full-band table](../results/design/candidates.csv) for 31–35 mm diameters and 3.5–8.5 mm feed offsets at 0.1 mm increments. The 81 tones and two calibration grids give 338,742 reflection calculations for 2,091 candidate geometries. The susceptibility to εr in the sensitivity table varies only modal frequency. It is an illustration, not a fabrication specification. The models omit cover loading, feed-line transformation, copper and mask thickness, switch states, neighboring modules and manufacturing variations.

## AI solver option

[Arena Physica's Heaviside-2](https://www.arenaphysica.com/publications/heaviside-2) is a recent learned electromagnetic model aimed at antenna and interconnect work. None of these results are from that service. Check whether it accepts this ground stack, finite board, through probes, eight ports and material loss. A useful evaluation would hold back a few openEMS and measured cases, then compare complex S11, isolation, band-edge error and resonance drift. A fast model that misses the match minimum by a sizable fraction of the 80 MHz band would need recalibration.

## P1 design choices

Use one four-layer FR4 board in air, two orthogonal feeds per element and the existing 50 mm width within the 70 mm limit. Keep the 800 mm ring, module count and mounting holes fixed. The objective is the least bad reflection over 2.400–2.480 GHz. The −10 dB line is a visual reference only.

Run `python shortlist.py` for two more screens.

* [Square cavity estimates](../results/design/square.csv) cover 27.5–31.5 mm sides and 3.5–8.5 mm offsets. Approximate the TM10 field with a sine from the center. For unity peak edge voltage, integrating the squared field gives a modal capacitance ε₀ εr s²/(2h). Use R = 2 Q h sin²(π r/s)/(ω ε₀ εr s²) in SI units, the fringing frequency above, and trial launch terms 0.97 nH and 0.35 Ω from the disk. Take the worst of Q = 25, 30 and 35. The resulting 29.8 mm square with 7.7 mm offset merits a field solve. Comparing its −6.84 dB estimate directly with the fitted disk’s −7.48 dB would confuse different uncertainties.
* [Pitch study](../results/design/pitch.csv) sweeps 50–69 mm at 0.1 mm increments. At the ring center all azimuths have equal path lengths. Sum complex phasors for the 16 transmit/receive height combinations over the 81 frequencies and either one pose or 31 poses spaced 20 mm. Find the half-power crossings of this normalized scalar point response. Minimize fixed-ring width with at least 5 mm of board beyond the disk as a provisional mechanical margin. At 68.8 mm pitch the outer centers are ±103.2 mm and the disk has 5.15 mm left at each end. Fixed width drops from 136.37 to 122.06 mm. Translated width changes from 40.31 to 40.26 mm. This optimizes one central metric. It does not bound off-axis sidelobes, penetration, bracket detuning or mutual coupling.

## Testing with only the radios

Order matched masked and exposed prototypes together if the design passes electrical review. Keep laminate, finish, board thickness, cable routing and mounting identical. The exposed pads have no paste apertures. Confirm the fabricator's surface treatment and plated-hole mask treatment. The field model uses a perfect conductor without solder mask for both.

1. Mount a fixed reference radio facing the test module in air. Mark position, polarization and antenna height. Warm up and log board IDs, firmware, gain, TX power and temperature.
2. Alternate masked, exposed, exposed, masked at each placement. Repeat the sequence after removing and remounting. Swap transmitter and receiver. Test all eight feed states and both reference polarizations. Repeat at a second distance to reveal room reflections.
3. At each supported frequency, record gain and median received power, clipping fraction, noise with TX off and variation across repeats. Use identical gain or calibrated gain correction. Compare the weakest tone and paired differences across the usable frequencies. Record missing tones explicitly. Ordinary Wi-Fi channels need not realize the simulated 1 MHz grid.
4. For IQ, subtract DC, estimate frequency offset, reference each burst to a pilot and track phase scatter through retunes and resets. Test a known displacement. If phase is unstable, retain the power comparison only.

These are end-to-end link measurements. A power dip can arise from either antenna, switch loss, gain drift or a room null. They cannot isolate S11 or certify return loss. Stable channel errors can be calibrated. A lost signal-to-noise margin cannot be restored by calibration.

## Independent field results

![Full-wave validation](../results/design/validation.png)

The [completed tests](../results/design/validation.csv) confirm improved in-band reflection for the 33.3 mm disk and 7.5 mm feed. Worst S11 is −7.63 dB at 0.625 mm lateral spacing and −6.25 dB at 0.5 mm. The minima occur at 2.438 and 2.452 GHz. The 14 MHz shift requires further refinement. P1 remains a candidate prototype.

The original 29.8 mm square resonates at 2.349 GHz and gives −1.79 dB worst in-band S11. Refit its own complex port response with the square frequency and sine overlap equations. This selects 28.7 mm with 7.6 mm offsets and predicts −7.75 dB. Run `python compare.py` to reproduce this recalibration and `python finalists.py` on a solver host to test it alongside a 0.375 mm disk grid. Both jobs use two threads.

The first square run had zero energy because floating-point grid coordinates missed the exact excitation location. It was stopped and excluded. The corrected solver rounds grid and port coordinates consistently. The completed sq12 run has nonzero excitation and reached the −60 dB decay criterion. All archived shortlisted results completed before the step limit.

The full eight-port P1 board matrix, mask loading and assembled ring remain unverified. Their geometry should use the eventual validated dimensions and 68.8 mm pitch. No AI solver output has been used.

## P2 selection after completed follow-up runs

Both disk20 and square2 completed below the 50,000-step limit. The square at 28.7 mm with 7.6 mm feeds has its minimum at 2.445 GHz. S11 at 2.400, 2.440 and 2.480 GHz is −7.01, −16.11 and −8.64 dB. The finest disk minimum is at 2.464 GHz and its corresponding values are −4.99, −11.18 and −13.54 dB. The square wins the worst-band objective by 2.02 dB in these tests.

P2 updates both KiCad finishes, the 32-module SolidCraft assembly and drawings to the square geometry. Pitch stays 68.8 mm. Original circular features are suppressed in SolidCraft history. Square patches have two probe holes and 0.035 mm copper thickness. Each modeled copper volume is 28.805922 mm³, matching (28.7² − 2π × 0.325²) × 0.035. Both PCB variants pass DRC with zero violations and zero unconnected pads. All 322 CAD bodies are closed.

This comparison uses isolated, unmasked, ideal probe-fed patches on the nominal stack. The final square needs an independent mesh check, then all eight board ports with actual pitch and feed routing, followed by switch terminations and mask variation. Neither finalist met the −10 dB guide across the complete band.
