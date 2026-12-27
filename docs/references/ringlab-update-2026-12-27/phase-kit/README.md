# RingLab C5 phase turnaround experiment

Apply phase.patch from the root of https://github.com/ESPARGOS/esp-sdr using the upstream ESP-IDF environment. Base blob hashes are in base.txt. Host tests passed on extracted upstream files. Firmware compilation and physical tests are outstanding.

    git apply --check /path/to/phase.patch
    git apply /path/to/phase.patch
    idf.py set-target esp32c5
    idf.py -DRINGLAB_C5_PHASE=ON build

The option is cached. Set it OFF and rebuild to disable the commands. Flash according to upstream instructions. Do not run TX with an antenna attached. Use a terminated shielded fixture with appropriate attenuation and isolation between pilot source and DUT. Check the transmitted spectrum and power independently. The ZSDR C5 convention passes MHz to esp_phy_wifi_tx_tone, while the generic IDF header describes channel numbers. Verify the exact linked RF test library on a spectrum analyzer before interpreting any results. The requested backoff is 120 quarter-dB units, not an absolute power guarantee. The 100 us dwell excludes PHY call overhead and is not a hardware timeout.

Use the default 2412 MHz setting, disabled CAPPHASE, fixed gain and 240 MHz CPU. Feed an independent, continuous pilot offset from center. Close the upstream UI. Install numpy and pyserial. Substitute the measured signed pilot frequency from the raw I minus jQ spectrum. Start with RX only.

    python bench.py /dev/ttyACM0 250000 baseline
    python bench.py /dev/ttyACM0 250000 run --rounds 100 --enable-bench-tx

Commands return PAIR followed by sample count, pre-capture cycles including copy, turnaround cycles, and analog channel wrapper calls before/during/after switching. Then two raw little-endian arrays of 1024 words each at nominal 80 MS/s. No serial transfer between captures. IDLE waits without transmitting. FULL requests one CW pulse followed by regular RX setup. HOLD uses the same pulse and restores RX clocks, filter and gain without an explicit RX retune unless calibration is stale. No vendor PHY writes are suppressed. The .npy files retain gain bits and raw samples.

Compare circular spread of residual_deg across modes and check both fit columns, gain, clipping and analog call counts. A narrow, reproducible nonzero shift may be calibratable. A wide IDLE distribution means the test itself needs work. The wrapper only detects calls routed through that symbol. Zero counts cannot prove PLL continuity. Cycle timestamps mark software calls, not ADC triggers. The residual is diagnostic only and includes sampling jitter, pilot frequency error and possible USB-era drift between trials. Verify TX phase separately with a coherent external receiver. This is not a picosecond accuracy test. No arbitrary TX or simultaneous RX/TX is included.

Host smoke test from patched checkout

    gcc -Wall -Wextra -Werror -I main/families/c5_c6_c61 /path/to/test.c -o /tmp/phase-test
    /tmp/phase-test

The test mocks vendor calls and tests command sequencing, error handling and payload order only.
