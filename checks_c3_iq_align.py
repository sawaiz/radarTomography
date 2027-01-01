"""Check the C3 IQ estimator, command harness, patch and simulation results."""
import importlib.util
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import types
import zlib

import numpy as np


ROOT = Path(__file__).resolve().parent
FW = ROOT / "firmware/c3_iq_align"
COMMON = FW / "main/common"
SUMMARY = ROOT / "results/c3_iq_align/summary.json"
FIGURE = ROOT / "renders/c3_iq_align_simulation.png"
NOTE = ROOT / "docs/hex64/A18-c3-iq-alignment-firmware.md"
PATCH = FW / "esp-sdr-c3-iqalign.patch"
BASE = "18edfec1d3ca0477a99aaf9c7a4158bb55ee7b0b"


def run_cc(source, executable):
    flags = ["-fsanitize=address,undefined", "-fno-sanitize-recover=undefined"]
    with tempfile.TemporaryDirectory() as probe_dir:
        probe = Path(probe_dir) / "probe.c"
        probe.write_text("int main(void) { return 0; }\n")
        result = subprocess.run(
            ["cc", *flags, str(probe), "-o", str(Path(probe_dir) / "probe")],
            capture_output=True,
        )
        if result.returncode != 0:
            flags = []
    subprocess.run(
        [
            "cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
            *flags, "-I" + str(COMMON),
            str(COMMON / "sawaiz_iq_align.c"), str(source), "-lm",
            "-o", str(executable),
        ],
        check=True,
    )
    subprocess.run(
        [str(executable)], check=True,
        env={"ASAN_OPTIONS": "detect_leaks=0"},
    )


def edited_files(patch_text):
    """Return added file contents for every new-file section of a git patch."""
    result = {}
    current = None
    new_file = False
    in_hunk = False
    lines = []
    for line in patch_text.splitlines():
        if line.startswith("diff --git "):
            if current and new_file:
                result[current] = "\n".join(lines) + "\n"
            current = None
            new_file = False
            in_hunk = False
            lines = []
            continue
        if line.startswith("new file mode "):
            new_file = True
        elif line.startswith("+++ b/"):
            current = line[6:]
        elif line.startswith("@@ "):
            in_hunk = True
        elif current and new_file and in_hunk:
            if line.startswith("+"):
                lines.append(line[1:])
            elif line.startswith("-"):
                raise AssertionError(f"unexpected deletion in new file {current}")
    if current and new_file:
        result[current] = "\n".join(lines) + "\n"
    return result


def check_patch():
    patch = PATCH.read_text()
    added = edited_files(patch)
    expected = {
        "main/common/sawaiz_deadline.h": COMMON / "sawaiz_deadline.h",
        "main/common/sawaiz_rotate.h": COMMON / "sawaiz_rotate.h",
        "main/common/sawaiz_iqtx.h": COMMON / "sawaiz_iqtx.h",
        "main/common/sawaiz_fixture.h": COMMON / "sawaiz_fixture.h",
        "main/common/sawaiz_tx_bench_command.h": COMMON / "sawaiz_tx_bench_command.h",
        "main/common/sawaiz_iq_align.c": COMMON / "sawaiz_iq_align.c",
        "main/common/sawaiz_iq_align.h": COMMON / "sawaiz_iq_align.h",
        "main/common/sawaiz_iqalign_command.h": COMMON / "sawaiz_iqalign_command.h",
    }
    assert set(added) == set(expected), set(added)
    for name, path in expected.items():
        assert added[name] == path.read_text(), name
    for marker in (
        "option(SAWAIZ_C3_IQALIGN",
        "SAWAIZ_C3_IQALIGN=1",
        "main/targets/esp32c3/receiver.c",
        "sawaiz_capture_start_us",
        "sawaiz_iqalign_command(line)",
        "IQ8 CAPPHASE IQALIGN",
    ):
        assert marker in patch, marker
    base = (FW / "esp-sdr-base.txt").read_text()
    assert f"commit: {BASE}" in base
    assert "GPL-3.0-or-later" in base


def check_capture_parser():
    spec = importlib.util.spec_from_file_location(
        "c3_iqalign_capture", FW / "capture_c3_iqalign.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    header = module.parse_header(
        b"IQALIGN 4096 0 0.4 1200.0 0.001 0.5 35.0 -0.5 "
        b"123456789 205 12345678\n"
    )
    assert header == {
        "samples": 4096,
        "rate_code": 0,
        "phase_rad": 0.4,
        "freq_offset_hz": 1200.0,
        "phase_rms_rad": 0.001,
        "freq_stderr_hz": 0.5,
        "snr_db": 35.0,
        "clock_scale_ppm": -0.5,
        "capture_start_local_us": 123456789,
        "capture_elapsed_us": 205,
        "crc32": 0x12345678,
    }
    decoded = module.decode_words(
        np.array([0x3FD | ((int(-250) & 0x3FF) << 10)], dtype="<u4")
    )
    assert tuple(decoded[0]) == (-3, 250)


def check_capture_flow(module):
    samples = 512
    words = np.arange(samples, dtype="<u4") * 2654435761
    payload = words.tobytes()
    crc = zlib.crc32(payload) & 0xFFFFFFFF
    header = (
        f"IQALIGN {samples} 0 0.4 1200.0 0.001 0.5 35.0 -0.5 "
        f"123456789 205 {crc:08x}\n"
    ).encode()

    class FakeSerial:
        def __init__(self, *args, **kwargs):
            self.lines = []
            self.payload = b""
            self.payload_offset = 0

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def write(self, data):
            command = data.decode().strip()
            if command.startswith("IQALIGN "):
                self.lines.append(header)
                self.payload = payload
            else:
                self.lines.append(b"OK\n")
            return len(data)

        def readline(self):
            return self.lines.pop(0)

        def read(self, size):
            value = self.payload[
                self.payload_offset:self.payload_offset + min(size, 257)
            ]
            self.payload_offset += len(value)
            return value

    previous = sys.modules.get("serial")
    sys.modules["serial"] = types.SimpleNamespace(Serial=FakeSerial)
    try:
        with tempfile.TemporaryDirectory() as directory:
            prefix = Path(directory) / "nodeA"
            record = module.capture(
                "fake", 115200, 1250000, 2413250000, samples, 80,
                prefix, ["GAIN MANUAL 42", "CAPPHASE FIXED 0"],
            )
            assert record["header"]["samples"] == samples
            assert record["header"]["crc32"] == crc
            assert (Path(str(prefix) + ".raw")).read_bytes() == payload
            saved = np.load(Path(str(prefix) + ".iq.npy"))
            assert saved.shape == (samples, 2)
            assert json.loads(
                Path(str(prefix) + ".json").read_text()
            )["header"]["capture_start_local_us"] == 123456789
    finally:
        if previous is None:
            del sys.modules["serial"]
        else:
            sys.modules["serial"] = previous


def check_simulation():
    data = json.loads(SUMMARY.read_text())
    assert data["status"].startswith("host simulation only")
    assert "not been run" in data["status"]
    model = data["model"]
    assert model["samples_per_capture"] == 16380
    assert model["sample_rates_msps"] == [80.0, 40.0, 16.0]
    assert model["trials"] == 12
    assert "absolute trigger epoch" in model["capture_start"]
    trials = data["trials"]
    assert len(trials) == 12
    clock_errors = []
    phase_errors = []
    for trial in trials:
        for node in ("A", "B"):
            error = (
                trial["clock_ppm_est"][node]
                - trial["clock_ppm_true"][node]
            )
            assert abs(error - trial["clock_ppm_error"][node]) < 1e-12
            clock_errors.append(abs(error))
            phase = trial["phase_error_rad"][node]
            phase_errors.append(abs(math.atan2(math.sin(phase), math.cos(phase))))
        assert abs(trial["clock_ppm_error"]["A"]) < 0.003
        assert abs(trial["clock_ppm_error"]["B"]) < 0.003
        assert trial["aligned_data_correlation"] > 0.98
        assert trial["aligned_data_correlation"] <= 1.0
        assert trial["phase_only_data_correlation"] < \
            trial["aligned_data_correlation"]
        assert trial["aligned_full_correlation"] > 0.98
        assert abs(trial["relative_timing_error_across_capture_ns"]) < 0.01
        assert abs(trial["residual_pilot_phase_deg"]) < 1.0
        assert trial["comparison_samples"] > 15000
    summary = data["summary"]
    assert abs(summary["max_abs_clock_error_ppm"] - max(clock_errors)) < 1e-12
    assert abs(summary["max_abs_phase_error_rad"] - max(phase_errors)) < 1e-12
    assert summary["max_abs_clock_error_ppm"] < 0.003
    assert summary["rms_clock_error_ppm"] < 0.001
    assert summary["min_aligned_data_correlation"] > 0.98
    assert summary["min_phase_only_data_correlation"] < \
        summary["min_aligned_data_correlation"]
    assert summary["max_phase_only_data_correlation"] < \
        summary["min_aligned_data_correlation"]
    assert summary["max_relative_timing_error_across_capture_ns"] < 0.01
    assert FIGURE.is_file() and FIGURE.stat().st_size > 20000


def check_docs():
    note = NOTE.read_text()
    for phrase in (
        "The continuous-pilot experiment remains unverified",
        "shared-reference estimate",
        "same true start",
        "Absolute epoch",
        "0.00162 ppm",
        "0.00050 ns",
        "GPL-3.0-or-later",
        BASE,
    ):
        assert phrase in note, phrase
    readme = (ROOT / "README.md").read_text()
    assert "A18-c3-iq-alignment-firmware.md" in readme
    assert "checks_c3_iq_align.py" in readme
    assert "docs/console/c3-phase.json" in readme
    runs = json.loads((ROOT / "docs/console/c3-phase.json").read_text())["runs"]
    assert {r["rate_msps"] for r in runs if r["gain"] == 44} >= {16, 40}
    for run in runs:
        assert run["crc_checked"] == 2 * run["turns"]
        assert run["valid"] + sum(run["rejected"].values()) == run["turns"]
    assert "A18-c3-iq-alignment-firmware.md" in (
        ROOT / "docs/hex64/A17-ringlab-iq-software-backlog.md"
    ).read_text()
    assert "checks_c3_iq_align.py" in (
        ROOT / "docs/tests/README.md"
    ).read_text()


def main():
    assert shutil.which("cc"), "Host C compiler required"
    with tempfile.TemporaryDirectory() as directory:
        directory = Path(directory)
        for header in ("driver/gpio.h","esp_rom_sys.h","esp_mac.h","esp_phy_cert_test.h"):
            (directory/header).parent.mkdir(exist_ok=True)
            (directory/header).touch()
        for role in ([], ["-DSAWAIZ_FIXTURE_TX=1"]):
            binary = directory / "test_fixture"
            subprocess.run(["cc","-std=c11","-Wall","-Wextra","-Werror",*role,
                            "-I"+str(COMMON),"-I"+str(directory),str(FW/"tests/test_fixture.c"),
                            "-o",str(binary)],check=True)
            subprocess.run([str(binary)],check=True)
        print("PASS: C3 fixture GPIO timeout, role identity, and TX/RX/TX command sequence")
        run_cc(FW / "tests/test_sawaiz_iq_align.c", directory / "test_iq")
        run_cc(FW / "tests/test_deadline.c", directory / "test_deadline")
        run_cc(FW / "tests/test_command.c", directory / "test_command")
        subprocess.run(
            [
                "cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                "-I" + str(COMMON), str(COMMON / "sawaiz_iq_align.c"),
                str(FW / "tools/align_cli.c"), "-lm",
                "-o", str(directory / "align_cli"),
            ],
            check=True,
        )
    check_patch()
    check_capture_parser()
    spec = importlib.util.spec_from_file_location(
        "c3_iqalign_capture", FW / "capture_c3_iqalign.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    check_capture_flow(module)
    check_simulation()
    check_docs()
    print("Passed: C3 IQ estimator and IQALIGN command host builds, gain/clip "
          "guards, patch content, capture parser/serial flow and 12-trial "
          "timing simulation.")


if __name__ == "__main__":
    main()
