"""Seeded irregular multi-inclusion density phantom.

The phantom is a star-shaped, multi-lobe object inside the central 400 mm
diameter target region. Density varies smoothly through the object and is
perturbed by three dense inclusions and one low-density inclusion. It is
defined analytically, so the same object can be represented at the fine
forward grid and the coarser reconstruction grid.
"""
from dataclasses import dataclass

import numpy as np

from .geometry import TARGET_RADIUS_MM, TRUTH_STEP_MM, Grid2D, make_grid

PHANTOM_SEED = 42
OBJECT_MAX_RADIUS_MM = 195.0


@dataclass(frozen=True)
class Phantom:
    grid: Grid2D
    density: np.ndarray
    support: np.ndarray
    shape_radius_mm: np.ndarray
    metadata: dict


def _parameters(seed: int):
    rng = np.random.default_rng(seed)
    radius = 150.0
    # The orders and amplitudes fix the scale; the phases make the shape
    # different for each seed while keeping the outer radius bounded.
    harmonics = [(3, 0.13), (5, 0.08), (2, 0.05), (7, 0.035)]
    phases = rng.uniform(0.0, 2.0 * np.pi, len(harmonics))
    base_phases = rng.uniform(0.0, 2.0 * np.pi, 4)

    inclusions = []
    for _ in range(10000):
        if len(inclusions) == 4:
            break
        angle = rng.uniform(0.0, 2.0 * np.pi)
        radius_i = rng.uniform(30.0, 120.0)
        sigma = rng.uniform(18.0, 30.0)
        rb = radius * (1.0 + sum(a * np.sin(m * angle + ph)
                                 for (m, a), ph in zip(harmonics, phases)))
        if radius_i + 1.8 * sigma > rb - 5.0:
            continue
        inclusions.append((radius_i * np.cos(angle), radius_i * np.sin(angle), sigma))
    if len(inclusions) != 4:
        raise RuntimeError("could not place four inclusions inside the phantom")

    amplitudes = [rng.uniform(0.25, 0.45) for _ in range(3)] + [-rng.uniform(0.25, 0.40)]
    rng.shuffle(amplitudes)
    return dict(
        seed=seed,
        radius_mm=radius,
        harmonics=harmonics,
        phases=phases.tolist(),
        base_phases=base_phases.tolist(),
        inclusions=[
            dict(x_mm=float(x), y_mm=float(y), sigma_mm=float(sigma), amplitude=float(amp))
            for (x, y, sigma), amp in zip(inclusions, amplitudes)
        ],
        density_clip=(0.03, 1.0),
        object_max_radius_mm=OBJECT_MAX_RADIUS_MM,
    )


def _evaluate(X, Y, params):
    theta = np.arctan2(Y, X)
    r = np.hypot(X, Y)
    boundary = params["radius_mm"] * (
        1.0 + sum(a * np.sin(m * theta + ph)
                  for (m, a), ph in zip(params["harmonics"], params["phases"]))
    )
    shape = (r <= boundary) & (r <= params["object_max_radius_mm"])

    ph = params["base_phases"]
    base = (
        0.43
        + 0.10 * np.sin(0.021 * X + ph[0]) * np.cos(0.018 * Y + ph[1])
        + 0.06 * np.sin(0.031 * (X + Y) + ph[2])
        + 0.04 * np.cos(0.039 * (X - Y) + ph[3])
    )
    for inclusion in params["inclusions"]:
        base = base + inclusion["amplitude"] * np.exp(
            -((X - inclusion["x_mm"]) ** 2 + (Y - inclusion["y_mm"]) ** 2)
            / (2.0 * inclusion["sigma_mm"] ** 2)
        )
    density = np.where(shape, np.clip(base, *params["density_clip"]), 0.0)
    return density, shape, boundary


def make_phantom(step_mm: float = TRUTH_STEP_MM, seed: int = PHANTOM_SEED,
                 radius_mm: float = TARGET_RADIUS_MM) -> Phantom:
    grid = make_grid(step_mm, radius_mm)
    params = _parameters(seed)
    density, support, boundary = _evaluate(grid.X_mm, grid.Y_mm, params)
    # The analytic shape is already bounded inside 195 mm; keep that guarantee
    # if a future phantom parameter set is changed.
    support &= np.hypot(grid.X_mm, grid.Y_mm) <= OBJECT_MAX_RADIUS_MM
    density = np.where(support, density, 0.0)
    return Phantom(grid, density, support, boundary, params)


def coarse_truth(fine_density: np.ndarray, fine: Grid2D, coarse: Grid2D) -> np.ndarray:
    """Aggregate a 2-D fine-grid density onto the coarse reconstruction grid."""
    ratio = fine.n_side // coarse.n_side
    if ratio * coarse.n_side != fine.n_side:
        raise ValueError("fine grid must be an integer refinement of the coarse grid")
    return fine_density.reshape(
        coarse.n_side, ratio, coarse.n_side, ratio
    ).mean(axis=(1, 3))

