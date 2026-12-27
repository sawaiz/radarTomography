"""Validate the generated A1b 2-D tomography data and reconstruction."""
import json
from pathlib import Path

import numpy as np

from .born2d import BornLayer
from .geometry import RECON_STEP_MM, make_grid
from .inverse import reconstruction_metrics


def main(out_dir: Path = Path("results/tomography/a1b_2d")):
    measurements = np.load(out_dir / "measurements.npz", allow_pickle=False)
    phantom = np.load(out_dir / "phantom.npz", allow_pickle=False)
    recon = np.load(out_dir / "reconstruction.npz", allow_pickle=False)
    summary = json.loads((out_dir / "summary.json").read_text())

    n = 48
    off = ~np.eye(n, dtype=bool)
    assert measurements["frequencies_ghz"].shape == (81,)
    assert np.allclose(measurements["frequencies_ghz"], np.arange(2400, 2481) / 1000.0)
    assert measurements["nodes_mm"].shape == (n, 2)
    assert measurements["empty_ideal"].shape == (81, n, n)
    assert all(np.isfinite(measurements[k]).all() for k in measurements.files)
    assert all(
        np.abs(measurements[k][:, np.arange(n), np.arange(n)]).max() == 0.0
        for k in ("empty_ideal", "loaded_ideal", "empty_noisy", "loaded_noisy")
    )
    np.testing.assert_allclose(
        measurements["loaded_ideal"],
        measurements["empty_ideal"] + measurements["scatter_ideal"],
        atol=1e-15,
    )
    np.testing.assert_allclose(
        measurements["loaded_noisy"],
        measurements["empty_noisy"] + measurements["scatter_noisy"],
        atol=1e-15,
    )
    # The loaded/empty direct field is reciprocal before calibration errors.
    np.testing.assert_allclose(
        measurements["scatter_ideal"],
        measurements["scatter_ideal"].transpose(0, 2, 1),
        atol=1e-14,
    )
    noise_residual = measurements["scatter_noisy"] - measurements["scatter_ideal"]
    noise_rms = float(np.sqrt(np.mean(np.abs(noise_residual[:, off]) ** 2)))
    expected = summary["forward"]["noise"]["noise_sigma"]
    assert 0.97 * expected < noise_rms < 1.03 * expected

    grid = make_grid(RECON_STEP_MM)
    model = BornLayer(grid)
    rng = np.random.default_rng(7)
    x = rng.random(model.n_inside)
    y = (rng.standard_normal((model.n_freq, n, n))
         + 1j * rng.standard_normal((model.n_freq, n, n)))
    y[:, np.arange(n), np.arange(n)] = 0.0
    lhs = np.vdot(model.forward(x), y)
    rhs = np.vdot(x, model.adjoint(y))
    assert abs(lhs - rhs) / abs(lhs) < 1e-12

    assert phantom["fine_density"].shape == (160, 160)
    assert phantom["coarse_truth"].shape == (80, 80)
    assert recon["ideal"].shape == (80, 80)
    assert recon["noisy"].shape == (80, 80)
    assert np.isfinite(recon["ideal"]).all() and np.isfinite(recon["noisy"]).all()
    assert recon["ideal"].min() >= 0.0 and recon["ideal"].max() <= 1.0
    assert recon["noisy"].min() >= 0.0 and recon["noisy"].max() <= 1.0

    metrics = reconstruction_metrics(
        recon["truth_coarse"], recon["ideal"], recon["truth_support"],
        recon["coarse_mask"],
    )
    for key in ("nrmse", "pearson_r", "support_iou_at_0.05"):
        assert np.isclose(metrics[key], summary["metrics_ideal"][key])

    print(
        "Passed: 81 tones × 2,256 ordered channels, empty/loaded identities, "
        "reciprocity, noise level, Born adjoint identity, and reconstruction "
        "bounds/metrics."
    )


if __name__ == "__main__":
    main()

