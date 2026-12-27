"""Validate the coherent multi-TX Born experiment."""
import json
from pathlib import Path

import numpy as np

from .born2d import BornLayer
from .geometry import CONTRAST_PER_DENSITY, N_NODES, RECON_STEP_MM, TARGET_RADIUS_MM, make_grid
from .multitx import WeightedTransmitLayer, harmonics


def main(out_dir: Path = Path("results/tomography/a1b_multitx")):
    summary = json.loads((out_dir / "summary.json").read_text())
    data = np.load(out_dir / "pattern_data.npz", allow_pickle=False)
    recon = np.load(out_dir / "reconstruction.npz", allow_pickle=False)
    weights = np.load(out_dir / "pattern_weights.npz", allow_pickle=False)
    assert data["sequential_data"].shape == (114, 48, 48)
    assert data["harmonic8"].shape == (114, 8, 48)
    assert data["harmonic16"].shape == (114, 16, 48)
    assert data["random16"].shape == (114, 16, 48)
    assert data["focus16"].shape == (114, 16, 48)
    assert "harmonic48_weights" in weights.files
    assert recon["sequential48_density"].shape == (80, 80)
    for name in summary["scenario_order"]:
        assert np.isfinite(recon[f"{name}_density"]).all()
    # A 48-mode full-rank DFT basis must be equivalent to the sequential data.
    assert data["harmonic48"].shape == data["sequential_data"].shape
    assert np.isclose(
        summary["scenarios"]["harmonic48"]["metrics"]["nrmse"],
        summary["baseline_metrics"]["nrmse"], atol=0.001,
    )
    W = harmonics(48, 48)
    np.testing.assert_allclose(W @ W.conj().T, np.eye(48), atol=1e-12)
    # Check the weighted forward/adjoint identity on the actual coarse model.
    grid = make_grid(RECON_STEP_MM, TARGET_RADIUS_MM)
    model = BornLayer(
        grid, freqs_ghz=data["frequencies_ghz"],
        contrast_per_density=CONTRAST_PER_DENSITY,
    )
    W16 = harmonics(48, 16)
    layer = WeightedTransmitLayer(model, W16)
    rng = np.random.default_rng(17)
    x = rng.random(model.n_inside)
    y = rng.standard_normal(layer.data_shape) + 1j * rng.standard_normal(layer.data_shape)
    lhs = np.vdot(layer.forward(x), y)
    rhs = np.vdot(x, layer.adjoint(y))
    assert abs(lhs - rhs) / abs(lhs) < 1e-11
    print(
        "Passed: sequential/multi-TX data shapes, 48-mode full-rank equivalence, "
        "unitary harmonic basis, weighted forward/adjoint identity, and "
        "reconstruction maps."
    )


if __name__ == "__main__":
    main()

