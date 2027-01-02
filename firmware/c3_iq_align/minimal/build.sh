#!/usr/bin/env bash
# Build only. Run from a patched ESP-SDR checkout in the pinned IDF environment.
set -eo pipefail
src=$(cd "$(dirname "$0")" && pwd)
test "$(git -C "${IDF_PATH:?source ESP-IDF export.sh}" rev-parse HEAD)" = 25fe69f946311abdaf9ad56591f25fedbc20ac98
test -f main/targets/esp32c3/sram_guard.ld
test -f components/esp-dsp/CMakeLists.txt
work=$(mktemp -d "$PWD/minimal-rx.XXXXXX")
echo "Isolated receiver in $work"
cp -R main components CMakeLists.txt partitions*.csv sdkconfig.defaults* firmware-targets.json tools "$work/"
cd "$work"
cp "$src/receiver.c" main/targets/esp32c3/
sed -e 's/^CONFIG_ESP_SDR_UART_ENABLED=y$/# CONFIG_ESP_SDR_UART_ENABLED is not set/' \
    -e 's/^CONFIG_ESP_MAIN_TASK_STACK_SIZE=.*/CONFIG_ESP_MAIN_TASK_STACK_SIZE=6144/' \
    sdkconfig.defaults.esp32c3 > sdkconfig-min
idf.py -B build-min -DIDF_TARGET=esp32c3 -DSDKCONFIG="$PWD/sdkconfig-min" \
    -DSDKCONFIG_DEFAULTS=sdkconfig.defaults.esp32c3 -DSAWAIZ_C3_IQALIGN=ON \
    -DSAWAIZ_FIXTURE_TX=OFF -DSAWAIZ_ROTATE=OFF -DSAWAIZ_IQTX=OFF build
cmake --build build-min --target merge-bin
grep -qx 'CONFIG_ESP_MAIN_TASK_STACK_SIZE=6144' sdkconfig-min
grep -qx '# CONFIG_ESP_SDR_UART_ENABLED is not set' sdkconfig-min
