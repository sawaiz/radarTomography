"""Validate the native one-transmitter chest results and their report."""
from pathlib import Path
import csv
import json

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / "results/tomography/focus32/openems32"


def main():
    loaded = np.load(DEST / "torso.npz")
    empty = np.load(DEST / "empty.npz")
    high = np.load(DEST / "timing_high_128H_torso.npz")
    assert int(loaded["tx"]) == int(empty["tx"]) == int(high["tx"]) == 128
    assert str(loaded["pol"]) == str(empty["pol"]) == str(high["pol"]) == "H"
    rx = np.delete(np.arange(256), 128)
    assert np.array_equal(loaded["rx"], rx)
    assert np.array_equal(empty["rx"], rx)
    assert np.array_equal(high["rx"], rx)
    assert np.allclose(loaded["f_GHz"], [2.4, 2.42, 2.44, 2.46, 2.48])
    assert np.allclose(high["f_GHz"], [5.725, 5.75, 5.775, 5.8, 5.825, 5.85, 5.875])
    assert np.allclose(loaded["nodes_mm"], empty["nodes_mm"])
    assert np.allclose(loaded["time_s"][0], 0.0)
    assert loaded["iq"].shape == (5, 255, 2)
    assert empty["iq"].shape == (5, 255, 2)
    assert high["iq"].shape == (7, 255, 2)
    assert loaded["field"].shape == (255, len(loaded["time_s"]), 2)
    assert empty["field"].shape == (255, len(empty["time_s"]), 2)
    assert high["field"].shape == (255, 65, 2)
    for result in (loaded, empty, high):
        assert np.isfinite(result["iq"]).all()
        assert np.isfinite(result["field"]).all()
        assert np.max(abs(result["iq"])) > 0

    low_log = (DEST / "low_128H_torso.log").read_text()
    empty_log = (DEST / "low_128H_empty.log").read_text()
    high_log = (DEST / "timing_high_128H_torso.log").read_text()
    assert "Time for 616 iterations with 3069495.00 cells" in low_log
    assert "Speed: 32.55 MCells/s" in low_log
    assert "Time for 632 iterations with 3069495.00 cells" in empty_log
    assert "Speed: 33.39 MCells/s" in empty_log
    assert "Time for 256 iterations with 15463539.00 cells" in high_log
    assert "Speed: 47.73 MCells/s" in high_log
    assert "smaller than three times the excitation" in high_log
    assert "Max. number of timesteps was reached" in high_log

    summary = json.loads((DEST / "summary.json").read_text())
    assert summary["status"].startswith("native low-band one-transmitter")
    assert summary["tx_device"] == 128 and summary["receivers"] == 255
    assert "not an A16 tile" in summary["source_model"]
    assert summary["runtime_convergence"]["loaded_steps"] == 616
    assert summary["runtime_convergence"]["empty_steps"] == 632
    assert summary["high_band_timing_run"]["status"].startswith("not valid")
    assert summary["high_band_timing_run"]["solver_s"] == 82.93
    assert abs(summary["high_band_timing_run"]["operator_build_s"] - 579.28) < 0.02
    assert abs(loaded["elapsed"] - summary["elapsed_s"]["loaded"]) < 1e-9
    assert abs(empty["elapsed"] - summary["elapsed_s"]["empty"]) < 1e-9

    lines = (DEST / "readings.csv").read_text().splitlines()
    assert len(lines) == 5 * 255 + 1
    with open(DEST / "readings.csv") as stream:
        row = next(csv.DictReader(stream))
    assert {"loaded_H_re", "empty_V_im", "difference_field_db"} <= set(row)
    assert (DEST / "receivers.png").stat().st_size > 50000
    assert "Complete 2026-12-28 02:11:06" in (
        DEST / "benchmark.log"
    ).read_text()
    assert (ROOT / "em/torso32/report.py").exists()
    print(
        "Passed: native chest32 one-TX low-band torso/empty data, reported "
        "statistics, high-band timing-only warning and report artifacts."
    )


if __name__ == "__main__":
    main()
