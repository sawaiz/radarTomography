# Microwave Tomography console

The [desktop](../../apps/c3_desktop/index.html) and [large-control](../../apps/c3_vision/index.html) viewers use the same DSP code. Open either file locally for simulation and replay. For USB capture and the optional CSI bridge, run this from the repository root with the C3 Python environment installed.

```sh
MPLCONFIGDIR=$PWD/build/mpl .venv/bin/python firmware/c3_iq_align/live_dashboard.py
```

Open [the console](http://127.0.0.1:8765/) or [the receiver](http://127.0.0.1:8765/#rx). When the earlier dashboard owns port 8765, append `--port 8766 --companion` and use [this receiver](http://127.0.0.1:8766/#rx). Only one process should control the USB device. Stop the original watch first. Capture starts idle.

## Chirp Lab

[Compare five waveforms, import C3 recordings and estimate displacement sensitivity](chirp.md).

## C3 receiver

![Receiver with saved synthetic C3 IQ](rx.png)

1. Try **Open raw IQ** with [the synthetic bench file](../../results/c3_bench/demo_preview/nodeA.raw). Match the sample rate to the recording. A bare file contains no clock metadata.
2. For hardware, use a C3 with compatible ESP-SDR receive firmware. The project's rotating TX/RX firmware has a different command protocol. Select the serial port, rate, wire format and optionally a center and gain. Leave unchanged preserves device state.
3. **Single burst** reads one RAM buffer. **Start repeat** collects 5, 10, 20 or 40 buffers or runs until stopped. USB only starts the next acquisition as soon as the transfer finishes. Timed intervals add a wait between bursts. **Pause display** leaves acquisition running. **Stop capture** lets the current transfer finish.
4. Switch between the latest burst and scrolling history (480 rows). Use peak hold, auto scale and the constellation to inspect signals. Clear view retains the files. Download the latest raw buffer before it rolls out. Each worker keeps at most 40 raw/JSON pairs in its own directory under `results/c3_bench/live/`, either `watch` or `console-watch`. Archive important data separately.

### ESP-SDR integration

The receiver uses the serial protocol from [ESP-SDR firmware](https://github.com/ESPARGOS/esp-sdr/tree/18edfec1d3ca0477a99aaf9c7a4158bb55ee7b0b) (GPL-3.0-or-later). See the [upstream web receiver](https://espargos.net/espsdr/app/) and [installer](https://espargos.net/espsdr/app/flash.html). Flashing replaces the installed application. The console sends capture commands only when requested.

* At 16, 40 and 80 MS/s a 16,380-sample buffer spans about 1.024, 0.410 and 0.205 ms. USB gaps prevent phase-continuous streaming. A faster sample clock does not extend RF tuning to 915 MHz.
* CAP uses 32-bit words with signed 10-bit I and inverted Q in bits 0–9 and 10–19. CAP20 packs the two 10-bit components. CAP16 reduces them to signed 8-bit components. The host checks burst CRCs and saves canonical words. The FFT uses a Hann window, 50% overlap, 256–2048 bins and linear power averaging over 1, 8 or 32 windows. Upstream on-device SPEC is a separate path.
* The UI offers 2412–2472 MHz in 5 MHz steps and manual gain indices 0–79. Verify tuning and gain on the actual firmware. Gain indices are not dB and dBFS is relative to digital full scale. Use a known reference signal for power calibration.

## Array experiments

![Simulated MUSIC scan](music.png)

The nine views follow the [ESPARGOS demonstrations](https://espargos.net/). The dark typography and grid take inspiration from [Standards Manual](https://standardsmanual.com/). Check the source badge before interpreting a plot.

| View | Inputs and interpretation |
|---|---|
| Spatial spectrum | MUSIC and conventional beam power from simulated or calibrated CSI. Assumes a regular array and zero elevation. |
| MIMO radar | Simulation or a phase-aligned radar data cube. Range and Doppler FFTs followed by an angle scan. |
| Azimuth–delay | Relative channel delay against bearing. Interpolated bins do not increase bandwidth. |
| Camera overlay | Local camera permission and a simulated or CSI-derived beam map. Align the camera and array before interpreting angles. |
| TX beamforming | Simulated weights and IQ for two beams. No RF transmission. |
| Antenna phases, instantaneous CSI, phase history, time of arrival | Simulation, imported CSI or the optional live bridge. Delay is relative to the channel reference. |

**Sessions** opens C3 analyzer `viewer.json` and rotation `session.json`. **3D reconstructions** opens saved studies. Four independent Super Minis can test individual links and repeatability. They need timing and phase calibration before their measurements can support coherent array processing. A single waterfall cannot reconstruct a volume.

### File and live sources

* `SAWAIZ_CSI_1` JSON uses `layout` (4x1, 4x2, 8x1, 6x4 or 8x4), `spacing` in wavelengths, `mhz`, `bw` in MHz and `frames[frame][antenna][bin][I,Q]` with 8–256 bins. Use row-major element order. Export a simulation frame for an example.
* `MICROWAVE_RADAR_1` JSON uses `mhz`, `bw` (10, 20, 40 or 80 MHz) and `samples[pulse][virtual channel][tone][I,Q]`. Use 64 pulses spaced 2 ms apart, eight phase-aligned channels from 2 TX × 4 RX and 64 uniformly spaced tones. Range assumes a round trip. At 20 MHz one range bin is about 7.49 m.
* With the [ESPARGOS SDK](https://espargos.net/docs/) installed, run `python apps/rf/bridge.py CONTROLLER_ADDRESS --channel 6` for one 2 × 4 board. Set `--spacing` to the actual pitch in wavelengths. The bridge configures Wi-Fi, calibrates LLTF and publishes the latest frame to `results/c3_bench/live/csi.json`. Choose **Live ESPARGOS CSI**. Frames expire after four seconds. This integration awaits a physical board test.

Edit [the source](../../apps/rf/) and run `.venv/bin/python apps/rf/build.py` to regenerate both viewers. Test without a connected radio using `.venv/bin/python firmware/c3_iq_align/tests/test_live_dashboard.py`. Historical filenames and SAWAIZ wire identifiers remain compatible.
