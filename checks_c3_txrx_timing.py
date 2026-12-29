"""Verify the TX->RX->TX timing C module, safety guards, and ps-timing summary."""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FW = ROOT / "firmware/c3_iq_align"
COMMON = FW / "main/common"
SUMMARY = ROOT / "results/c3_txrx_ps_timing/summary.json"
FIG = ROOT / "renders/c3_txrx_ps_timing.png"


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "test_txrx_timing"
        flags = ["-fsanitize=address,undefined", "-fno-sanitize-recover=undefined"]
        probe = Path(tmp) / "probe.c"
        probe.write_text("int main(void) { return 0; }\n")
        if subprocess.run(["cc", *flags, str(probe), "-o", str(Path(tmp) / "p")], capture_output=True).returncode != 0:
            flags = []
        subprocess.run(
            ["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", *flags,
             "-I" + str(COMMON),
             str(COMMON / "sawaiz_iq_align.c"),
             str(COMMON / "sawaiz_txrx_timing.c"),
             str(FW / "tests/test_txrx_timing.c"),
             "-lm", "-o", str(exe)],
            check=True,
        )
        subprocess.run([str(exe)], check=True, env={"ASAN_OPTIONS": "detect_leaks=0"})

    assert SUMMARY.exists() and FIG.exists()
    data = json.loads(SUMMARY.read_text())
    assert data["modes"]["preserved"]["verdict"] == "coherent"
    assert data["modes"]["det_37"]["verdict"] == "coherent"
    assert abs(data["modes"]["det_37"]["mean_deg"] - 37.0) < 2.0
    assert data["modes"]["random"]["verdict"] == "incoherent"
    assert data["modes"]["random"]["resultant_R"] < 0.35
    assert data["epoch_timing_crlb_ps_at_20db"]["40 MHz (HT40)"] < 10.0
    print("Passed: TX->RX->TX C estimator, safety-token guards, 5-mode continuity simulation, and ps-timing CRLB checks.")


if __name__ == "__main__":
    main()
