# A switched sub-GHz receiver for the A19 ring

Build one bench instrument shared by the antennas. Keep the existing C5 Wi-Fi path independent. Start with cables and attenuators, then two isolated antenna coupons and a stationary phantom. This is a feasibility plan and a synthetic software test. No hardware sensitivity or clinical claim follows.

## Signal path

```text
25 MHz TCXO with two buffered outputs
 ├─ ADF4351 at f → switched filter → attenuator → directional coupler → TX selector
 │                                               └→ reference pad → mixer A
 └─ ADF4351 at f − 12.5 kHz → filtered LO driver → splitter → mixers A and B

RX selector → preselector → step pad / bypassable LNA → mixer B
A and B → separate terminated IF filters and gain → PCM1808 L and R
24.576 MHz oscillator → PCM1808 master → I²S → Pico 2 PIO → DMA → USB → Pi 5
```

* [ADF4351](https://www.analog.com/en/products/adf4351.html) covers the proposed 200–1000 MHz checkout sweep. First use 512 MHz and 650 MHz, then test 256 and 915 MHz. Only combine bands with measured usable transmission. Check PLL divider and fractional spur choices at each tone. Sharing a reference stabilizes the beat but does not guarantee phase following a retune.
* [ADE-5+](https://www.minicircuits.com/WebStore/dashboard.html?model=ADE-5%2B) needs about +7 dBm LO per mixer. Allow at least +12 dBm before a two-way split with losses, then measure each port. Use 50 Ω terminations and isolate the LO distribution from the RX chain. A real IF also accepts the image at f − 25 kHz. Test with TX muted and change the IF offset to identify interferers. Use quadrature hardware if images dominate.
* Start with no PA, fixed gain per calibrated path, shielding between channels and a bypassable RX gain stage. Check worst direct coupling for compression. Route a known through signal to both receivers to track channel imbalance. Keep the TX monitor connected throughout. It cannot remove errors after the tap. Calibrate each switch, cable, gain state and frequency at the antenna plane. Measuring true S11 also requires reverse-wave sampling and reflection standards.
* A two-port bench needs no switch matrix. For 16 antennas use independent TX and RX selectors plus a per-port T/R switch and terminated idle paths. Interlock against selecting the same antenna, mute before switching, and characterize matrix leakage with loads. A port is one feed. Dual polarization doubles the port count. Use a separate balanced split loop with selectable matching before attempting to reuse the magnetic windings. Isolate both bridge and pickup electronics. No sub-GHz match is established on the current tile.
* [PCM1808](https://www.ti.com/lit/ds/symlink/pcm1808.pdf) uses 5 V analog and 3.3 V digital. Use independent AC-coupled gain and anti-alias filters with a passband around 12.5 kHz. Check channel bleed with one input terminated. Its 24-bit format does not guarantee 24-bit precision. Use two synchronized separate converters if bleed or drift limits subtraction.

## Controller and data

The [Pi 5 RP1](https://www.raspberrypi.com/news/piolib-a-userspace-library-for-pio-control/) has four PIO state machines. It can run the experiment with PIOLib or hardware I²S and SPI, provided Linux capture never drops frames. Prefer a [Pico 2](https://www.raspberrypi.com/products/raspberry-pi-pico-2/) for repeatable timing and USB isolation of host scheduling. Neither GPIO interface directly digitizes RF.

1. Use hardware SPI with separate latch enables for the PLLs. Wait for both lock detects and verify beat stability. Tune once per frequency, then cycle all paths.
2. Use PIO for timed mute, switch latch and frame counting. Use a second state machine to sample ADC data against BCLK and LRCLK. Observe the I²S one-bit delay. DMA continuously into alternating stereo buffers. At 96 kframes/s and two 32-bit slots the stream is 768 kB/s. One 192-frame window is 1536 bytes. Flag overruns, clipping, loss of reference and unlocked PLLs.
3. Discard switching transients including ADC filter history. Begin with 1 ms and measure step settling. Capture 2 ms or 25 nominal beat cycles. On the CPU compute the complex 12.5 kHz coefficient of each channel, then divide scene by reference. Preserve raw frames during bring-up. Log TX, RX, Hz, gain, time, temperature, reference, complex ratio and flags.
4. Subtract calibrated empty and uniform references. Replay sequential columns with complex weights for virtual focusing. Motion during acquisition invalidates this equivalence. Future simultaneous TX needs phase-coherent RF distribution, phase and gain control and monitoring per source.

For the magnetic path alone, PIO can time a low-frequency square wave through an external current driver, polarity reversal, blanking and lock-in windows. Use a filtered driver and measure current before interpreting the pickup. At 150 MHz an ideal two-instruction loop tops out at 75 MHz. GPIO harmonics have no calibrated amplitude, purity or isolation. Keep them out of the RF drive plan.

## Timing and acceptance

Run `python3 experiments/pio_rf/bench.py`. The test uses random common phase, a synthetic −20 dB link, 20 ppm sample-clock error and independent noise of 10⁻⁵ RMS relative to unit peak. It verifies the complex ratio math only. It omits RF leakage, spurs, ADC crosstalk and environmental drift.

41 tones × 16 × 15 directed pairs take about 29.6 s with one scene receiver, allowing 2 ms per tuning and 3 ms per path. Four scene lanes reduce this to 8.0 s. A 256-port scan takes about 134 minutes with one lane. These estimates exclude host overhead, reference scans and retries. Scale to more simultaneous receivers only after measuring drift.

First collect 1,000 through measurements with retunes and switch cycles, then repeat with calibrated attenuation, both ports terminated, cable swaps and phantom blanks. Measure the 95th percentile complex blank residual relative to the loaded signal under the same processing as the target. For the [simulated −78.3 dB change](../../results/tomography/phase_ring/echo.csv) at 512 MHz, a 6 dB margin would require less than −84.3 dB residual in that metric. This corresponds to about 61 ppm amplitude or 0.0035° phase if one error dominates. Set the actual threshold using the measured phantom contrast. If a cable test fails, fix leakage and channel stability before buying a ring.

## One-off USD allowances

| Item | Range |
|---|---:|
| Two synthesizer paths including support circuits | $55–90 |
| Two mixers | $15–30 |
| RF reference, LO driver, splitter, coupler, filters and RX gain | $45–100 |
| ADC, oscillator, IF gain and filters, Pico 2 | $15–35 |
| PCB, shielding, regulators and connectors | $30–70 |
| **Two-port prototype** | **$160–325** |

Planning figures exclude Pi host, instruments, labor, shipping, tax and antennas. For 16 ports provision another $80–200 for selectors, T/R switches, terminations, routing and cables, subject to measured isolation. Price anchors include [ADF4351](https://www.digikey.com/en/products/detail/analog-devices-inc/ADF4351BCPZ/3340515) and [PCM1808](https://www.digikey.com/en/products/detail/texas-instruments/PCM1808PWR/1573355). A borrowed two-port VNA is the fastest first test of the antenna and phantom before ordering parts.
