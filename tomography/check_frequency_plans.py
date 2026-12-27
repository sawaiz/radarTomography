"""Validate the Born frequency-plan data and result files."""
import json
from pathlib import Path

import numpy as np


def main(out_dir: Path = Path("results/tomography/a1b_frequency_plans")):
    summary = json.loads((out_dir / "summary.json").read_text())
    maps = np.load(out_dir / "reconstructions.npz", allow_pickle=False)
    assert maps["coarse_truth"].shape == (80, 80)
    expected = {
        "ideal81": (81, 1),
        "ht20_1ch": (56, 1),
        "ht20_4ch": (224, 4),
        "ht40_1ch": (114, 1),
        "ht40_3ch": (242, 3),
    }
    for name, (n_tones, n_channels) in expected.items():
        entry = summary["plans"][name]
        assert entry["n_tones_unique"] == n_tones
        assert entry["n_channel_captures"] == n_channels
        assert entry["data_shape"] == [n_tones, 48, 48]
        assert len(entry["frequency_range_ghz"]) == 2
        assert 32.0 < entry["psf_fwhm_mm_x"] < 33.0
        d = np.load(out_dir / f"measurements_{name}.npz", allow_pickle=False)
        assert d["scatter_ideal"].shape == (n_tones, 48, 48)
        assert d["scatter_noisy"].shape == (n_tones, 48, 48)
        assert np.isfinite(d["scatter_noisy"]).all()
        assert np.abs(d["scatter_ideal"][:, np.arange(48), np.arange(48)]).max() == 0
        assert maps[f"{name}_ideal"].shape == (80, 80)
        assert maps[f"{name}_noisy"].shape == (80, 80)
        assert np.isfinite(maps[f"{name}_noisy"]).all()
    # The synthetic ideal test is the A5 reference geometry; its metrics should
    # match the earlier A5 summary.
    a5 = json.loads(
        (Path("results/tomography/a1b_2d/summary.json")).read_text()
    )
    assert np.isclose(
        summary["plans"]["ideal81"]["noisy"]["metrics"]["nrmse"],
        a5["metrics_noisy"]["nrmse"], atol=1e-6,
    )
    assert summary["plans"]["ideal81"]["native_wifi"] is False
    assert summary["plans"]["ht20_4ch"]["native_wifi"] is True
    print(
        "Passed: five frequency plans, 81/56/224/114/242-tone grids, all "
        "48×48 measurement shapes, reconstruction maps, and A5 reference match."
    )


if __name__ == "__main__":
    main()
