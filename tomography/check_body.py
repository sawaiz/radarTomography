"""Validate the torso multi-capture data and reconstruction outputs."""
import json
from pathlib import Path

import numpy as np

from .born2d import BornLayer, null_correct_and_drift_correct
from .geometry import RECON_STEP_MM, make_grid
from .inverse import dielectric_metrics


def main(out_dir: Path = Path("results/tomography/a1b_body_2d")):
    phantom = np.load(out_dir / "body_phantom.npz", allow_pickle=False)
    measurements = np.load(out_dir / "measurements.npz", allow_pickle=False)
    recon = np.load(out_dir / "reconstruction.npz", allow_pickle=False)
    summary = json.loads((out_dir / "summary.json").read_text())

    n_nodes = 48
    n_captures = summary["geometry"]["n_captures"]
    assert phantom["fine_tissue"].shape == (160, 160)
    assert phantom["fine_epsilon_r"].shape == (160, 160)
    assert phantom["coarse_epsilon_r"].shape == (80, 80)
    assert measurements["empty_captures"].shape == (n_captures, 81, n_nodes, n_nodes)
    assert measurements["loaded_captures"].shape == (n_captures, 81, n_nodes, n_nodes)
    for key in ("empty_captures", "loaded_captures", "single_nulled",
                "multicapture_nulled", "scatter_ideal"):
        assert np.isfinite(measurements[key]).all()
        if measurements[key].ndim >= 3:
            assert np.abs(
                measurements[key][..., np.arange(n_nodes), np.arange(n_nodes)]
            ).max() == 0.0

    np.testing.assert_allclose(
        measurements["single_nulled"],
        measurements["loaded_captures"][0] - measurements["empty_captures"][0],
        atol=2e-5,
    )
    np.testing.assert_allclose(
        measurements["multicapture_nulled"],
        measurements["loaded_captures"].mean(0) - measurements["empty_captures"].mean(0),
        atol=2e-5,
    )
    np.testing.assert_allclose(
        measurements["drift_corrected_nulled"],
        null_correct_and_drift_correct(
            measurements["empty_captures"], measurements["loaded_captures"]
        )["nulled"],
        atol=2e-5,
    )
    true_sigma = summary["acquisition"]["noise_sigma"]
    empty_noise = float(measurements["empty_noise_estimate"])
    assert 0.95 * true_sigma < empty_noise < 1.05 * true_sigma
    assert summary["anti_aliasing"]["repeated_captures_add_spatial_samples"] is False

    grid = make_grid(RECON_STEP_MM)
    model = BornLayer(grid, contrast_per_density=1.0)
    rng = np.random.default_rng(13)
    x_re = rng.random(model.n_inside)
    x_im = rng.random(model.n_inside) * 0.5
    y = (rng.standard_normal((model.n_freq, n_nodes, n_nodes))
         + 1j * rng.standard_normal((model.n_freq, n_nodes, n_nodes)))
    y[:, np.arange(n_nodes), np.arange(n_nodes)] = 0.0
    chi = x_re + 1j * x_im
    lhs = np.vdot(model.forward(chi), y)
    rhs = np.vdot(chi, model.adjoint(y))
    assert abs(lhs - rhs) / abs(lhs) < 1e-11

    for key in ("single_epsilon_r", "single_sigma", "multicapture_epsilon_r",
                "multicapture_sigma", "ideal_epsilon_r", "ideal_sigma"):
        image = recon[key]
        assert image.shape == (80, 80)
        assert np.isfinite(image).all()

    truth_eps = recon["truth_epsilon_r"]
    met = dielectric_metrics(
        truth_eps, recon["truth_sigma"], recon["multicapture_epsilon_r"],
        recon["multicapture_sigma"], recon["truth_support"], recon["coarse_mask"],
    )
    assert np.isclose(
        met["epsilon_r"]["nrmse_percent"],
        summary["reconstruction"]["multicapture"]["metrics"]["epsilon_r"]["nrmse_percent"],
    )
    print(
        "Passed: torso tissue maps, 8×81×48×48 paired captures, empty-nulled "
        "identities, drift-corrected array identity, empty-noise estimate, "
        "complex-contrast adjoint, reconstruction bounds and metrics."
    )


if __name__ == "__main__":
    main()
