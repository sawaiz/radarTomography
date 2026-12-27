"""HEX-A1b one-layer geometry and 2-D reconstruction grids.

All distances are millimetres and frequencies are GHz, matching the existing
HEX analysis scripts (C = 299.792458 mm*GHz).
"""
from dataclasses import dataclass
import math

import numpy as np

C_MM_GHZ = 299.792458
A1B_RING_RADIUS_MM = 60.0 / (2.0 * math.tan(math.pi / 48.0))
N_NODES = 48
TARGET_RADIUS_MM = 200.0
TRUTH_STEP_MM = 2.5
RECON_STEP_MM = 5.0
FREQUENCIES_GHZ = np.arange(2400, 2481, dtype=float) / 1000.0
CONTRAST_PER_DENSITY = 0.15


@dataclass(frozen=True)
class Grid2D:
    """A square grid clipped to a central circular target region."""

    step_mm: float
    radius_mm: float
    centers_mm: np.ndarray
    X_mm: np.ndarray
    Y_mm: np.ndarray
    mask: np.ndarray
    points_mm: np.ndarray

    @property
    def n_side(self) -> int:
        return len(self.centers_mm)

    @property
    def shape(self):
        return self.X_mm.shape

    @property
    def n_inside(self) -> int:
        return int(self.mask.sum())

    @property
    def pixel_area_mm2(self) -> float:
        return self.step_mm ** 2


def make_grid(step_mm: float = TRUTH_STEP_MM,
              radius_mm: float = TARGET_RADIUS_MM) -> Grid2D:
    """Return cell-centre coordinates and a circular target mask."""
    n = int(round(2.0 * radius_mm / step_mm))
    if not math.isclose(n * step_mm, 2.0 * radius_mm, rel_tol=0.0, abs_tol=1e-9):
        raise ValueError("target diameter must be an integer number of grid steps")
    centers = -radius_mm + step_mm / 2.0 + np.arange(n) * step_mm
    X, Y = np.meshgrid(centers, centers, indexing="ij")
    mask = X ** 2 + Y ** 2 <= radius_mm ** 2
    points = np.column_stack([X[mask], Y[mask]])
    return Grid2D(step_mm, radius_mm, centers, X, Y, mask, points)


def ring_nodes(n: int = N_NODES, radius_mm: float = A1B_RING_RADIUS_MM):
    """Coordinates of the 48 module centres in one A1b layer."""
    theta = 2.0 * np.pi * np.arange(n) / n
    nodes = radius_mm * np.column_stack([np.cos(theta), np.sin(theta)])
    return nodes, theta

