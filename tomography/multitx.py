"""Coherent simultaneous multi-transmitter illumination for the Born testbed.

The weighted layer applies the same transmit weights at every frequency to all
single-TX Born fields. It is an idealised full-duplex/bistatic illumination
model: a separate receive aperture is required in hardware, or a TDD group
split with only cross-link pairs.
"""
import numpy as np


class WeightedTransmitLayer:
    """Map a real density to weighted simultaneous-TX fields.

    Parameters
    ----------
    base_layer : BornLayer
        A layer with the same frequencies/nodes, typically the coarse model.
    weights : array (n_patterns, n_tx) or (n_freq, n_patterns, n_tx)
        Complex transmit weights. Rows are normalized patterns.
    """

    def __init__(self, base_layer, weights):
        self.base = base_layer
        self.grid = base_layer.grid
        weights = np.asarray(weights, complex)
        if weights.ndim == 2:
            weights = np.broadcast_to(
                weights[None, :, :],
                (base_layer.n_freq,) + weights.shape,
            ).copy()
        if weights.ndim != 3 or weights.shape[0] != base_layer.n_freq:
            raise ValueError("weights must be (patterns, tx) or (freq, patterns, tx)")
        if weights.shape[2] != base_layer.n_nodes:
            raise ValueError("weights must cover every TX node")
        self.weights = weights
        self.n_freq = base_layer.n_freq
        self.n_patterns = weights.shape[1]
        self.n_nodes = base_layer.n_nodes
        self.n_data = self.n_freq * self.n_patterns * self.n_nodes
        self.data_shape = (self.n_freq, self.n_patterns, self.n_nodes)

    def forward(self, density):
        full = self.base.forward(density)  # f, tx, rx, diagonal zero
        return np.einsum("frt,fty->fry", self.weights, full)

    def adjoint(self, field):
        y = np.asarray(field, complex)
        if y.shape != self.data_shape:
            raise ValueError("weighted field has the wrong shape")
        full_adj = np.einsum("frt,fry->fty", self.weights.conj(), y)
        return self.base.adjoint(full_adj)


def harmonics(n_tx, n_patterns, normalized=True):
    """Angular harmonic TX patterns exp(i m theta), m centred around zero."""
    theta = 2 * np.pi * np.arange(n_tx) / n_tx
    modes = np.arange(n_patterns) - (n_patterns - 1) // 2
    weights = np.exp(1j * modes[:, None] * theta[None, :])
    if normalized:
        weights = weights / np.sqrt(n_tx)
    return weights


def random_patterns(n_tx, n_patterns, seed=20261231, normalized=True):
    rng = np.random.default_rng(seed)
    weights = rng.standard_normal((n_patterns, n_tx)) + 1j * rng.standard_normal(
        (n_patterns, n_tx)
    )
    if normalized:
        weights = weights / np.sqrt(np.sum(np.abs(weights) ** 2, axis=1, keepdims=True))
    return weights


def focused_patterns(base_layer, focus_indices, normalized=True):
    """Phase-conjugate focusing on coarse-grid voxel indices, one per row.

    Returns frequency-dependent patterns of shape (frequency, focus, tx).
    """
    focus_indices = np.asarray(focus_indices, int)
    # Build only F x focus x TX, not a second copy of all Green matrices.
    weights = np.stack([
        G[:, focus_indices].conj().T for G in base_layer.G
    ])  # f, focus, tx
    if normalized:
        weights = weights / np.sqrt(np.sum(np.abs(weights) ** 2, axis=2, keepdims=True))
    return weights


def incident_fields(base_layer, weights, frequency_index):
    """Incident field images on the coarse grid for all patterns."""
    # base.G[fi] rows=ports, columns=object pixels
    U = weights[frequency_index] @ base_layer.G[frequency_index]  # patterns, m
    return U
