# Reference-channel measurements

[RTL-SDR's account of Juha Vierinen's experiment](https://www.rtl-sdr.com/passive-radar-dual-coherent-channel-rtl-sdr/) describes two receivers sharing a clock. One observes the illuminating waveform and the other observes reflections. Here a C3 can provide a reference for a packet seen by other C3s. The USB hub supplies no common RF clock. A C3 acting as our transmitter makes the rotation experiment active. The external Wi-Fi packet analysis can use two receive-only boards.

## Three-board phase test

Run the [rotation firmware](../../firmware/c3_iq_align/ROTATION.md) at the same protocol version on all boards. These commands start low-power ESP-NOW transmissions. Check the port identities and choose unused output directories.

```powershell
Set-Location "$HOME\radarTomography\usb-four-67e89bd"
.\env\Scripts\python.exe reference-v1\rotate_c3.py --ports COM9 COM10 COM11 --gain 44 --rate-msps 40 --rounds 10 --output short-02
.\env\Scripts\python.exe reference-v1\rotate_c3.py --ports COM9 COM10 COM11 --gain 44 --rate-msps 16 --rounds 10 --output long-02
.\env\Scripts\python.exe reference-v1\replay_phase.py short-02 long-02 --output corrected-02
```

The [measured comparison](c3-phase.json) follows README row order. Each two-element metric gives the fixed complex gain result first and the drift-corrected result second. Replay checks every raw file against the original CRC, preserves rejected turns and refits the accepted pairs. It writes separate Sessions files and prints summary JSON. Raw IQ and board identifiers stay on the bench.

For each pair the host first removes the individual training-field frequency offsets. It estimates the remaining phase slope from the wrapped difference between two complex correlations centered at 4 and 19 µs after L-LTF start. The 15 µs separation makes offsets beyond ±33.3 kHz ambiguous. The processor advances the fitted phase to predict the 25–37 µs interval. The signed error is the angle of the inner product of that prediction with the observed samples. This tests prediction of the common signal and cannot establish absolute phase, range or target motion. In Sessions, select a turn to see signed errors before and after correction. Older recordings only display suppression.

## Four C3s on USB

Use the [four-board setup](../../firmware/c3_iq_align/SUPERMINI.md). No GPIO or firmware changes are needed for boards already on c3-rotate. Start with fixed positions, manual gain and a static scene. The host now saves reference_pairs in each valid slot of session.json. For A transmitting, BC uses B as reference and C as observer. BD and CD are also saved. Choose the most unobstructed reference for each sender and use the same pairs across scenes. Pairwise comparisons from one three-receiver event share data.

On Chimera the host scripts and offline desktop viewer are staged under the current user's radarTomography directory. Substitute four verified C3 rotation ports and a new output directory. This command initiates Wi-Fi packet transmission.

```powershell
Set-Location "$HOME\radarTomography\usb-four-67e89bd"
.\env\Scripts\python.exe reference-v1\rotate_c3.py --ports PORT_A PORT_B PORT_C PORT_D --rate-msps 40 --gain 42 --rounds 10 --output empty-01
```

Open the output session.json under **Sessions → Open session**. Try the [simulated pair](reference-example.json) without radios. Repeat empty, object, empty. Compare each lag profile against its empty-to-empty variation before interpreting changes.

![Simulated shared packet after reference cancellation](reference.png)

* Each receiver estimates fractional packet start and carrier frequency offset from the Wi-Fi training field. The host interpolates onto the same nominal time grid and derotates the payload. This removes the measured arrival difference from the plot.
* Between 13 and 25 µs after the fitted training start the processor fits a complex scalar from reference to observer. The original method applies that scalar directly to a separate interval from 25 to 37 µs. New sessions also apply the phase slope above. Suppression is 10 log10 of observer energy divided by residual energy on that second interval. A negative value means cancellation degraded the signal.
* The plot correlates the center 10 µs of the validation reference against the observer and residual with fixed overlap. Both curves use the same normalization. Positive lag means later in the observer. Noise, gain errors, sample-rate skew and multipath all survive the subtraction. A reflection in the reference may remove real target energy. Very short delays merge with the direct signal.
* The archived scalar-only synthetic pair gives 31.06 dB suppression with independent carrier offsets and no injected echo. This is a cancellation check. There is no target detection claim. A separate unit test injects a delayed copy at 150 ns and checks its residual peak.

## Receive-only recording pair

From the repository root, use two independent 16,380-word CAP files containing the same compatible Wi-Fi packet. Specify the actual capture settings. The command checks clipping, gain, training fit and common payload similarity. Similarity alone cannot prove packet identity. Sequential waterfall files from one radio are unsuitable.

```sh
.venv/bin/python firmware/c3_iq_align/reference_radar.py --packet ref.raw observer.raw --center-mhz 2412 --rate-msps 40 --save pair.json
```

## Delay and Doppler with a coherent source

A 12 µs analysis interval gives roughly 83 kHz Fourier spacing. Human motion needs much longer phase-consistent observation. The current C3 rotation reboots radios between turns and cannot directly supply that observation. The following separate processor accepts two aligned, continuous complex .npy vectors with a common clock, corrected carrier and time-aligned direct path. It subtracts a zero-delay reference, forms overlapping-reference block correlations and Hann-windows the slow-time FFT. It can attenuate slow targets near zero delay. Block length limits unambiguous Doppler to ±fs/(2 × block) with sensitivity falling near the edges. The maximum lag must be smaller than the block.

```sh
.venv/bin/python firmware/c3_iq_align/reference_radar.py --save demo.npz
.venv/bin/python firmware/c3_iq_align/reference_radar.py --coherent ref.npy observer.npy --fs 256000 --block 256 --max-lag 64 --save map.npz
```

The seeded one-second demo recovers a 37 Hz, 13-sample (50.78125 µs) copy about 40 dB below the direct path. The file contains excess_delay_us, doppler_hz and power_db. A peak is the largest residual bin, with no statistical detection threshold. Excess delay is a path difference. Bistatic position needs additional geometry.

## TUM packet timing

[FabScene](https://fabscene.com/new/news/esp32-c3-wifi-hidden-timestamp-distance-measurement-tum/) reports roughly 1.5 ns timestamp precision and a separate line-of-sight test distinguishing 2 m changes at 5–15 m. These are different metrics. The [TUM implementation](https://github.com/tum-itsec/timestamps-unchained) uses separate generic-eval firmware. This project imports its event CSV. It does not expose those timestamps inside rotation firmware.

```sh
.venv/bin/python firmware/c3_iq_align/path_timing.py packets test.csv --calibration baseline.csv --known-m 2
```

Acquire the independent baseline at a measured 2 m in this example. Keep the same radios, channel, firmware and orientation. The existing double-sided two-way estimator uses alternating frame triples. The new calibration subtracts the baseline median bias and reports the median, 10th and 90th percentiles and relative clock ratio. Overlapping triples share frames, so these percentiles indicate spread rather than confidence bounds. A fixed bias correction cannot remove changing multipath or synchronize carrier phase.
