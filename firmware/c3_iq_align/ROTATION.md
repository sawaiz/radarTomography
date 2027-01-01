# Three stock C3 boards rotating through TX and RX

For four boards use the [four-board rotation and antenna sweep](SUPERMINI.md). The three-board procedure below remains supported.

Flash the same **c3-rotate** image to A, B and C. Each board uses one chip antenna and a USB data cable. No antenna switch, additional access point, shared GPIO or fixture transmitter is used. The rotation image boots idle and accepts only the rotation protocol. The separate c3-rx image still supports the older receive-only diagnostics.

| Turn | Sender | First receiver | Second receiver | Difference |
|---|---|---|---|---|
| 1 | A | B | C | C − B |
| 2 | B | A | C | C − A |
| 3 | C | A | B | B − A |

## Build and run

Use the [pinned ESP-SDR checkout, ESP-DSP submodule and patch](README.md#apply-and-build-on-c3) with ESP-IDF 6.2. From that patched checkout, set RING to the radarTomography repository. Back up any firmware you need before flashing. Repeat the flash command for each board. Use the correct port in place of PORT_A.

```sh
BENCH_ROLES=c3-rotate bash "$RING/firmware/c3_iq_align/build_bench.sh"
idf.py -B build-rotate -p PORT_A flash
```

Alternatively, flash the verified merged c3-rotate.bin at offset 0 with esptool. This overwrites the bootloader and partition table. Close serial monitors. From the radarTomography root, use Python with NumPy, SciPy and pyserial.

```sh
python firmware/c3_iq_align/tests/test_rotate.py
python firmware/c3_iq_align/pull_c3_bench.py --list-ports
python firmware/c3_iq_align/rotate_c3.py --ports PORT_A PORT_B PORT_C \
  --rounds 1 --gain 42 --output build/rotation/smoke
```

A successful round writes six CRC-checked raw captures, three slot.json files and session.json. Each .raw contains 16,380 little-endian 32-bit C3 words. The second receiver minus the first is reported in every valid slot. Outputs include device identifiers, so keep them local. A failed slot is marked invalid and the program exits nonzero. Use a new directory for each run.

Keep the boards stationary in a triangle and secure the USB cables. Start with ten empty rounds, then an object and another empty block, changing only the output directory and scene. Compare the amplitude change against empty-to-empty variability. Check how many slots pass. With at least two valid turns per sender the session reports sample standard deviations and circular phase concentration (0 dispersed, 1 tightly grouped). Expect phase to change on reboot. Verify that a change repeats after removing and replacing the object before using it for imaging.

## Sample rate comparison

Keep the 160 MHz CPU and channel 1 fixed. One image supports all rates. With the three boards flashed, run the following from the repository root using actual port names. A rejected round gives a nonzero exit status. Inspect each session even if some slots fail.

```sh
for rate in 40 16 80; do
  python firmware/c3_iq_align/rotate_c3.py --ports PORT_A PORT_B PORT_C \
    --rate-msps "$rate" --rounds 10 --gain 42 --output "build/rotation/empty-$rate"
done
```

The host keeps the original RX command at 16 MS/s. At 40 or 80 MS/s it requests the rate with ROTATE IQ and checks both receivers' rate and lead acknowledgments before TX. Old images will reject that command. The two RX clocks start from their own marker callbacks. These leads are relative to the nominal TX request, before channel contention.

| MS/s | Divider code | Delay from marker | Lead | Window | Latest packet start after nominal TX allowing 48 µs |
|---:|---:|---:|---:|---:|---:|
| 16 | 6 | 29,600 µs | 400 µs | 1,023.75 µs | 575.75 µs |
| 40 | 1 | 29,880 µs | 120 µs | 409.50 µs | 241.50 µs |
| 80 | 0 | 29,968 µs | 32 µs | 204.75 µs | 124.75 µs |

The old 400 µs lead left 9.5 µs at 40 MS/s and ended 195.25 µs before the nominal TX request at 80 MS/s. The estimator now scales its 8 µs training field, ambiguity guard, 40 µs post-start requirement and 13–37 µs payload comparison by rate. At 16 MS/s it also searches half-sample offsets to avoid missing narrow correlation peaks.

### Reproduce the synthetic comparison

```sh
python firmware/c3_iq_align/simulate_rotation_rates.py --trials 200 --seed 2412
```

[Results](rate_results.json) use the same paired signal, noise, frequency offsets and phases at every rate. The simulator uses a 400 MS/s waveform grid, an inverse FFT for the long training field, a periodic prefix and synthetic OFDM data. Signal amplitude is 50 ADC units with signed 10-bit quantization. The noise is band-limited to ±7.8 MHz with a nominal 20 dB signal-to-noise ratio. CFO is uniform over ±100 kHz. Each receiver has an independent uniform ±10 ppm sample-rate error. A second scene adds one echo at 25% amplitude, random phase and 25–110 ns delay per receiver. The model omits measured C3 filter response and actual Wi-Fi scheduling.

All 200 pairs in each scene passed at all three rates. Timing is the error in the difference of two local training-field positions against the simulated elapsed times from each capture start. Grid error instead scores against exact local sample indices and isolates estimator error. Phase is the wrapped receiver difference at the training-field start. All errors below are RMS.

| MS/s | Direct grid error | Direct elapsed time | Direct phase | Direct CFO | Echo elapsed time | Echo phase |
|---:|---:|---:|---:|---:|---:|---:|
| 16 | 1.316 ns | 4.32 ns | 1.29° | 796 Hz | 5.96 ns | 4.30° |
| 40 | 0.273 ns | 1.67 ns | 0.99° | 613 Hz | 4.15 ns | 4.10° |
| 80 | 0.273 ns | 0.93 ns | 0.96° | 601 Hz | 3.91 ns | 4.11° |

A separate 100,000-pair test per condition uses a shared uniform packet delay of 0–60 µs or 0–160 µs plus independent Gaussian callback skew of 12 µs standard deviation. Both buffers must contain the first 48 µs. At 16 and 40 MS/s all simulated pairs fit. At 80 MS/s 99.96% fit under light delay and 73.84% under variable delay. The old 400 µs lead gave zero coverage for both faster rates under these assumptions. This test measures available time, without RF loss or estimator rejection.

**Bench recommendation.** Start at 40 MS/s for a wider timing margin than 80 MS/s and nearly identical direct-path phase accuracy. Measure valid-slot fraction and empty-scene repeatability before deciding whether 80 MS/s is worthwhile. Both the rate and trigger lead change in this comparison. The nearly equal 40 and 80 MS/s grid errors show that the shorter lead accounts for much of the elapsed-time improvement. None of these errors is a range resolution.

## Late capture at 80 MS/s

For a busy channel, try the optional 16 µs lead after recording a standard 32 µs baseline. Flash the updated rotation image on all three boards. Keep placement, channel, gain and scene fixed. The stock CPU remains at 160 MHz.

```sh
python firmware/c3_iq_align/rotate_c3.py --ports PORT_A PORT_B PORT_C \
  --rate-msps 80 --late-80 --rounds 10 --gain 42 --output build/rotation/late80
```

The host sends ROTATE LATE and waits for both boards to acknowledge ARMED 80 16. If either fails to confirm, it skips transmission. The firmware starts RX 29,984 µs after the marker callback. The 204.75 µs buffer can now include 48 µs of a packet starting up to 140.75 µs after nominal TX. A launch already 16 µs late is rejected. The default 80 MS/s mode retains the 32 µs lead and accepts earlier arrivals. Both images use the same payload checks.

A [channel 6 simulation](../../results/tomography/night1230/README.md) recovered more pairs with the later trigger under variable delay. With light delay, a separate timing-only test saw a decline from 99.96% to 98.37%. Compare accepted pairs, missed windows, and empty-scene repeatability on hardware before selecting a lead. The simulated frequency sweep is separate from the firmware's fixed channel 1.

## Timing and interpretation

1. The host checks station MACs and requires both RX acknowledgments before TX. A normal [ESP-NOW](https://docs.espressif.com/projects/esp-idf/en/stable/esp32c3/api-reference/network/esp_now.html) broadcast on channel 1 carries a fresh slot token. Each observer checks the source and token. The sender requests 802.11g 6 Mb/s with a maximum power setting of 8 quarter-dBm units.
2. The marker opens a coarse window. TX requests one more broadcast 30 ms after its send callback. Each observer switches to manual-gain direct IQ and uses the rate-specific delay above. Channel contention and callback latency can cause a miss. Both USB streams drain concurrently. Boards restart between turns so the next sender begins with a clean Wi-Fi PHY.
3. The host searches raw IQ over carrier offsets, then jointly refines fractional lag and frequency using the [legacy long training field](https://www.mathworks.com/help/wlan/ref/wlanlltf.html). The coherent fit gives phase at the fitted training-field start and amplitude in ADC units. Only the 16 MS/s fit omits the outer two tones, which lie above Nyquist. Strong multipath can shift the fitted peak. The host rejects clipping, changing gain, weak or ambiguous fits and poorly correlated payloads. Payload correlation is a consistency check. It does not decode the pilot or guarantee identity on a busy channel.
4. The reported local lag includes capture-start skew. Phase includes independent local oscillators and receive-chain offsets. Neither quantity alone gives absolute propagation time, distance or calibrated phase. Restarting deliberately breaks phase continuity between turns. Do not coherently add slots without a separate reference. The first experiment measures repeatability and shared-packet acquisition.

If marker timeouts occur, check separation, channel traffic and board identity. If the pilot is missing, inspect the raw envelope for a truncated packet and check channel congestion. Lower gain for clipping. Keep the raw files from rejected slots for diagnosis. A disconnected or renumbered USB port may require a new run.

Chimera compiled and merged the image. Host tests exercise a complete mocked rotation, independent synthetic ADC inputs, rejected captures, circular statistics and arm failure. Physical packet reception, gain, phase stability and timing accuracy remain unverified.

## Cycle timing on the ESP32-C3

The rotating image uses [a bounded RISC-V loop](main/common/sawaiz_deadline.h) for the end of each local wait. The marker callbacks sample the C3 CPU cycle counter before queueing. Firmware v2 uses a 30 ms interval to allow RX calibration to finish. The host still supports v1 at 20 ms and rejects mixed groups before arming. Check interval_us in session.json. Subtract 10 ms from the table delays for v1. These are independent clocks. Keep dynamic frequency scaling disabled.

The task sleeps for most of the interval, then polls the microsecond timer until about 10 µs remain. It samples the wall timer and cycle counter again to recover from pauses in cycle counting during sleep. Only the remaining time uses the fixed 160 MHz conversion. RX enters the existing capture critical section before the final wait. TX keeps interrupts enabled. The loop reads the C3 machine performance counter, subtracts the target modulo 2³², branches on the signed difference and bounds retries with a countdown. A stalled counter, an implausibly early cycle reading or a delay of 150 µs or more rejects the attempt. The RX wall-clock check also rejects a delay reaching the selected lead. The SRAM ownership transfer and memory fence stay in their original order. RX records its software timestamp immediately after the trigger writes. Older builds took it before those writes.

On Chimera the linked rotation image has the five-instruction polling loop in internal RAM for both deadlines. The RX path has no timer call between the loop and the trigger stores. To inspect the actual code after a toolchain change, run this in the patched checkout with ESP-IDF active.

```sh
riscv32-esp-elf-objdump -d build-rotate/*.elf | sed -n '/<dump_trigger.*>:/,/^$/p; /<rotate_tx_due.*>:/,/^$/p'
```

Run the empty scene for at least ten rounds. For each valid raw capture, launch_offset_us equals adc_start_us minus marker_us minus the chosen marker delay in microseconds, including 29,984 for late capture. The launch_offset section in session.json includes the count, median and extremes per board, even for captures rejected by the IQ fit. Check missing slots and missed_window errors separately. A small repeatable offset includes register writes and timer quantization. Compare packet hit rate and the spread of ltf_us against the previous build in the same setup. The counter loop cannot remove radio callback latency, medium contention or independent oscillator phase. No physical jitter improvement has been measured yet.

## Clock options and the RF window

Keep these boards at **160 MHz CPU, fixed frequency, 40 MHz crystal, Wi-Fi channel 1 (2,412 MHz)**. The rotating capture uses the PHY dump divider for nominal 16, 40 or 80 MS/s complex IQ. At 16 MS/s the ideal complex sampling interval covers offsets from −8 to +8 MHz, approximately 2,404–2,420 MHz around channel 1. Analog response, filtering and aliasing affect the usable portion. A single capture cannot cleanly represent the entire 20 MHz Wi-Fi channel. See Espressif's [CPU and APB settings](https://docs.espressif.com/projects/esp-idf/en/stable/esp32c3/api-reference/system/power_management.html), [C3 clock tree](https://docs.espressif.com/projects/esp-idf/en/stable/esp32c3/api-reference/peripherals/clk_tree.html) and [crystal design guidance](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c3/schematic-checklist.html).

| Change considered | Likely effect | Decision |
|---|---|---|
| Supported CPU divider, 80 vs 160 MHz | Changes instruction throughput and cycles per microsecond. CPU selection alone does not retune the RF synthesizer or select the IQ divider. | Stay at 160 MHz. An 80 MHz experiment would need a matching build and new latency tests. |
| CPU above 160 MHz | Outside the supported C3 CPU settings. No inherent increase in received bandwidth. A modified PLL can affect other clocks and stability. | No overclock. |
| Change the crystal or shared clock source | Reference error can shift the carrier and derived clocks together. At 2,412 MHz, 10 ppm corresponds to 24.12 kHz per radio. | Keep the crystal unchanged. Measure carrier offset from IQ. |
| Change the channel | Moves the center frequency. Both observers and the sender must agree on the channel. | For a future sweep, retune all three together and recalibrate at each channel. |
| Change the PHY capture divider | Changes the nominal sample window. At 40 MS/s the same buffer lasts 409.5 µs instead of 1,023.75 µs. | Use the rate-specific leads and estimator above. Verify the actual filter response on hardware. |

In the original 20 ms design, a hypothetical 1% faster CPU with the old timing constants would put the cycle deadlines about 194 µs early for RX and 198 µs early for TX. The emulator injects this historical mismatch directly at the final guard. It does not model sleep, the new clock sampling step or PHY calibration. This is a timing mismatch example, not a hardware measurement. CPU overclocking cannot establish a common phase reference across independent radios.

## RV32 emulator regression

Use the matching rotation ELF with its symbol table retained. Debug sections are optional. From the repository root with the project virtual environment active, substitute the path to the matching ELF.

```sh
python -m pip install unicorn==2.1.4 pyelftools==0.33
python firmware/c3_iq_align/tests/emulate_rotate.py build/late80/rotation.elf --interval-us 20000
python firmware/c3_iq_align/tests/test_rotate.py
```

The [Unicorn test](tests/emulate_rotate.py) executes four linked RV32 routines. It supplies synthetic values for the C3 performance counter and microsecond timer, intercepts the RTOS queue send and records writes to memory-mapped registers. The test uses 160 cycles/µs and the pinned compiler's calling convention. The counter advances by a chosen amount per read, so the test checks control flow and register order without predicting execution time.

| Cases | Outcome on the stock build |
|---|---|
| 4 receive markers | Accepted a broadcast marker with the correct prefix and length. Rejected a pilot, a short marker and a unicast packet. |
| 2 transmit completions | Queued the success timestamp and the failure sentinel correctly. |
| 180 RX deadlines | Verified the six register writes and timestamp on success. Rejected cases left the registers and output timestamp untouched. |
| 42 TX deadlines | Checked the decision to request the pilot, including rollover, stalled counter, stale wall time, interruptions and clock mismatches. |

All 228 passed. The harness injects the expected divider bits and lateness bound for each RX rate. The host C tests separately check the rate-to-divider mapping. The ±1% CPU-only mismatch probes were evaluated 15 µs before the nominal deadline with a fixed wall timer. Both signs caused rejection on TX and RX. Counter-wrap cases include targets near zero, the signed boundary and the end of the 32-bit range. No clock settings were modified.

The tested ELF with debug sections removed has SHA-256 `16f638d370ba19afc6bd55ae591dbfdef98f7582ffb9905fcd7c1653921ef59b`. The four functions matched all 596 corresponding bytes in the merged image with SHA-256 `ce1dadf8384ed601ac481e9c1ecee0463344b795d419a9157cf48546b37180eb`. These checks do not boot ESP-IDF, emulate real ADC data, model RF propagation or exercise the radio scheduler. Use the three-board empty run to measure late packets, actual gain and phase repeatability.

## Chimera two-board baseline

Two C3 Super Minis were visible over USB under the table, within 1 m by the operator's estimate. A temporary single-receiver harness rotated the transmitter, rebooting between turns. Each board used its chip antenna, channel 1, the stock CPU clock, gain code 48 and 40 MS/s. No GPIO trigger was connected.

The original 20 ms firmware reported a pilot send error on eight consecutive attempts. After sampling the cycle counter again near launch, 7 of 20 attempts passed at 20 ms. Two diagnostic misses on COM9 reported 2,374 and 2,414 µs of lateness after the failed trigger and filter restore. Firmware v2 gives the receiver another 10 ms to prepare while keeping the 120 µs capture lead.

| v2 link | Valid IQ fits | Median fit quality | Median carrier offset |
|---|---:|---:|---:|
| COM9 to COM10 | 10/10 | 0.976 | −7.70 kHz |
| COM10 to COM9 | 9/10 | 0.979 | +7.52 kHz |

All 20 files passed CRC and independent host replay. One lacked a usable long training field. The median software launch offset was +2 µs on both receivers. Raw phase varied widely between restarts. These numbers describe a short link test. A simultaneous second receiver is still needed to evaluate differential phase and reference cancellation.

## Test phase repeatability across turns

Run the offline check on folders containing session.json and raw IQ from three boards at 40 or 80 MS/s. It reads previously accepted turns and verifies file sizes and CRCs. The 16 MS/s run lacks the full set of training tones and has a noninteger number of samples per symbol.

```sh
.venv/bin/python firmware/c3_iq_align/check_coherence.py build/three-usb/{three40g,g44r40,phase44check,three30}
```

For each sender, average the two long training symbols after receiver frequency correction. Use the existing packet timing fits, correct the fractional FFT start and form the observer spectrum times the conjugate reference spectrum. Compare each later packet with the first accepted packet from that sender. Fit one common phase rotation on 26 even tones and score the other 26. All tones contributed to the original timing and carrier offset fits, so the odd tones are held out only from the common rotation. Each range below spans three sender-specific medians of absolute wrapped error over turns and odd tones.

| Gain at 40 MS/s | Comparisons after baselines | Before rotation removal | After removal |
|---|---:|---:|---:|
| 40 | 22 | 71.9–130.0° | 5.7–8.7° |
| 44 | 23 | 42.9–118.3° | 4.8–6.2° |
| 44 repeat | 19 | 92.8–123.2° | 5.0–6.0° |
| 48 | 20 | 58.7–111.9° | 2.9–4.2° |

This measures the repeatability of spectral shape. A real common phase shift also disappears, and packet timing alignment removes much of a linear phase slope. These numbers do not measure carrier continuity or displacement resolution. Gain 48 had rejected turns including clipping. Compare yields as well as accepted errors.

### Next experiments

1. **USB only, current firmware.** Fix the boards and cables. Collect empty, known reflector, empty again at gain 44 and 40 MS/s. Use the same first empty spectrum as baseline for all three blocks, keeping sender and receiver order fixed. The script currently starts a new baseline per folder, so run one uninterrupted session and log object changes by round for this comparison. Look for changes above empty-to-empty spread that reverse after removal.
2. **Controlled motion.** Use the fixed-role procedure below with a stationary direct link and a reflector on a known translation stage. Repeat a zero-motion control between steps. Compare against a separately measured reference before assigning displacement to phase.
3. **Controlled reference.** Use the [shared pilot](../../docs/hex64/A18-c3-iq-alignment-firmware.md) to compare idle, retune and restart under stable illumination. The [C3 turnaround fixture](TIMING.md#guarded-txrxtx-fixture) requires the dedicated firmware and shielded setup described there. The archived [C5 phase kit](../../docs/references/ringlab-update-2026-12-27/phase-kit/README.md) is a separate implementation. Preserve a scene-independent phase reference for any test of absolute changes.

## Fixed-role pilot pairs

The same c3-rotate binary now supports a bounded fixed-role series as well as the original rotation. All three units must answer ROTATE PAIR? with PAIR 1 16 350000 160. Older rotation builds lack this command. No GPIO or external AP is required. The source uses channel 1, 6 Mb/s ESP-NOW broadcasts and the existing power cap. Arbitrary IQ replay stays off.

On Chimera verify the USB identities before using the example ports. The first port transmits. The remaining two are the ordered receiver pair. These commands start real Wi-Fi transmissions. Choose fresh output directories.

```powershell
Set-Location "$HOME\radarTomography\usb-four-67e89bd"
.\env\Scripts\python.exe reference-v1\fixed_pair.py --ports COM9 COM10 COM11 --gain 44 --gap 0 --count 16 --output run\0
.\env\Scripts\python.exe reference-v1\fixed_pair.py --ports COM10 COM9 COM11 --gain 44 --gap 0 --count 16 --output run\1
.\env\Scripts\python.exe reference-v1\fixed_pair.py --ports COM11 COM9 COM10 --gain 44 --gap 0 --count 16 --output run\2
.\env\Scripts\python.exe reference-v1\pair_phase.py run\0 run\1 run\2 --save run\analysis.json
```

* Both RX boards must acknowledge HOLD before SEND. One RL01 marker starts the entire series. Each board schedules from its local callback, with the first TX request 30 ms later and successive pairs 350 ms apart. RX starts nominally 160 µs before each request. USB drains both 16,380-word captures concurrently. A reset occurs at series end to restore the normal PHY. A missed deadline, stale receiver calibration or transport error can end the series early. Do not mix partial directories with completed runs.
* Each TX event queues RL02 and RL03 with a common per-event value and waits for both send completions. The gap argument adds 0–200 µs between requests. Actual spacing comes from IQ. Callback timestamps are software diagnostics. The host checks tokens and indices on USB, searches for two ordered L-LTF peaks, rejects ambiguous, clipped and gain-changing captures, and verifies payload similarity between receivers for each peak plus spacing agreement within 0.15 µs. It does not decode the over-air token. Unrelated traffic remains a possible confounder.
* For each capture the estimator removes per-receiver carrier offset estimated on pilot one. It multiplies the aligned second receiver by the conjugate of the first, sums in ten 8 µs blocks, unwraps the block phases and fits a straight line. The line and initial offsets predict the receiver-pair phase at the measured second L-LTF time. The second phase is used only for scoring. Detection, DC removal and sample quality checks use the full capture. A weak first-pilot block invalidates the fit.
* In [the summary](../../docs/console/c3-pairs.json), raw_deg is the uncorrected change, ltf_deg uses only training-field frequency estimates, corrected_deg adds the earlier 4-to-19 µs phase slope, and long_deg uses the 80 µs fit. intra_deg is the previous within-packet metric. All are medians of absolute wrapped errors. first_R is the circular concentration of first-pilot receiver phase within one series, from zero to one. The pooled results weight accepted turns equally.
* shifted_deg is a negative control. Keep each prediction and replace its observation with the next accepted second-pilot phase in that series, wrapping at the end.
* between_deg measures uncorrected phase change between consecutive first pilots. extrapolated_deg predicts the next first pilot using the previous fit and local ADC start timestamps. Comparisons skip rejected neighbors and series boundaries. A 350 ms extrapolation is very sensitive to clock errors. Only two adjacent comparisons survived in the longer-gap experiment. Random phase, drift, callback latency and timestamp errors cannot be separated from these data alone.

Use the short gap first. Test a longer delay only after checking how much of the second pilot fits. Keep the measurement geometry stationary for controls and record antenna orientation and cable routing. Run the independent-clock and injected-phase tests before changing the estimator.
