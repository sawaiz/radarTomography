#!/usr/bin/env bash
# Run in a patched ESP-SDR checkout with the pinned ESP-IDF environment active.
# Local bench images only. Never flashes, publishes or transmits.
set -eo pipefail
test -f main/common/sawaiz_fixture.h || { echo "Apply the RingLab patch first" >&2; exit 1; }
test -f components/esp-dsp/CMakeLists.txt || {
    echo "Missing ESP-DSP. Run git submodule update --init --recursive -- components/esp-dsp in the ESP-SDR checkout." >&2
    exit 1
}
test "$(git -C "${IDF_PATH:?source ESP-IDF export.sh}" rev-parse HEAD)" = 25fe69f946311abdaf9ad56591f25fedbc20ac98
out=${1:-"$PWD/bench-images"}
mkdir -p "$out"
out=$(cd "$out" && pwd)
run="$out/$(date -u +%Y%m%dT%H%M%SZ)-$$"
mkdir "$run"
echo "Bench artifacts in $run"
echo "$run" > "$out/latest.txt"
failed=0
read -r -a roles <<< "${BENCH_ROLES:-c3-rx c3-fixture-tx c5-rx c3-rotate}"
for role in "${roles[@]}"; do
    case "$role" in
        c3-rx|c3-fixture-tx|c5-rx|c3-rotate|c3-iq-tx) ;;
        *) echo "Unknown role $role" >&2; exit 1 ;;
    esac
    replay=OFF
    rotate=OFF
    target=esp32c3
    tx=OFF
    if [[ $role = c5-rx ]]; then target=esp32c5; fi
    if [[ $role = c3-fixture-tx ]]; then tx=ON; fi
    dir="$PWD/build-$target-$tx"
    config="$PWD/sdkconfig-$target-$tx"
    if [[ $role = c3-rotate ]]; then config="$PWD/sdkconfig-rotate"; rotate=ON; dir="$PWD/build-rotate"; fi
    if [[ $role = c3-iq-tx ]]; then config="$PWD/sdkconfig-iqtx"; tx=ON; replay=ON; dir="$PWD/build-iqtx"; fi
    echo "Building $role"
    if idf.py -B "$dir" -DIDF_TARGET="$target" -DSDKCONFIG="$config" \
        -DSDKCONFIG_DEFAULTS="sdkconfig.defaults.$target" -DSAWAIZ_C3_IQALIGN=ON \
        -DSAWAIZ_FIXTURE_TX="$tx" -DSAWAIZ_ROTATE="$rotate" -DSAWAIZ_IQTX="$replay" build >"$run/$role.log" 2>&1 &&
        cmake --build "$dir" --target merge-bin >>"$run/$role.log" 2>&1 &&
        test -s "$dir/merged-binary.bin" &&
        cp "$dir/merged-binary.bin" "$run/$role.bin"; then
        (cd "$run" && python3 -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest(),"",sys.argv[1])' "$role.bin" >>SHA256SUMS)
        echo "OK $role" | tee -a "$run/status.txt"
    else
        failed=1
        echo "FAIL $role" | tee -a "$run/status.txt"
        tail -n 15 "$run/$role.log"
    fi
done
exit "$failed"
