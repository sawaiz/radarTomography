"""A stylised 2-D human torso slice with IT'IS/Gabriel dielectric properties.

This is an anatomy-like torso phantom, not a segmented patient image. Tissue
compartments (skin, fat, muscle, lung, heart muscle, blood, cortical and
cancellous bone) are drawn as nested geometric regions inside the A1b
one-layer field of view. The permittivity and effective conductivity are the
IT'IS Foundation Tissue Properties Database values at 2.44 GHz, computed from
the Gabriel four-pole Cole-Cole parameters.

The database workbook values (materialparameterdatabasecurrent20240604) were
read from https://itis.swiss/virtual-population/tissue-properties/database/
dielectric-properties/ on 2026-12-27. The 2.44 GHz values used here are:

    tissue              eps_r      sigma_eff (S/m)
    skin                38.018     1.459
    fat                 10.824     0.267
    muscle              52.742     1.732
    lung (inflated)     20.484     0.801
    heart muscle        54.835     2.248
    blood               58.280     2.536
    bone (cortical)     11.387     0.392
    bone (cancellous)   18.560     0.802

The loss convention used by the synthetic forward model is
``epsilon = eps_r + i * sigma_eff / (omega * eps0)`` for an exp(-i*omega*t)
time dependence. The body is 320 mm wide and 220 mm deep, inside the 400 mm
diameter target region. It is an idealised torso, not a clinical scan.
"""
from dataclasses import dataclass

import numpy as np

from .geometry import TARGET_RADIUS_MM, TRUTH_STEP_MM, Grid2D, make_grid

IT_IS_FREQUENCY_GHZ = 2.44
IT_IS_URL = (
    "https://itis.swiss/virtual-population/tissue-properties/database/"
    "dielectric-properties/"
)
EPS0_F_PER_M = 8.8541878128e-12

TISSUE_NAMES = [
    "air",
    "skin",
    "fat",
    "muscle",
    "lung",
    "heart_muscle",
    "blood",
    "bone_cortical",
    "bone_cancellous",
]
TISSUE_ID = {name: i for i, name in enumerate(TISSUE_NAMES)}
TISSUE_PROPERTIES = {
    "air": (1.0, 0.0),
    "skin": (38.018, 1.459),
    "fat": (10.824, 0.267),
    "muscle": (52.742, 1.732),
    "lung": (20.484, 0.801),
    "heart_muscle": (54.835, 2.248),
    "blood": (58.280, 2.536),
    "bone_cortical": (11.387, 0.392),
    "bone_cancellous": (18.560, 0.802),
}

_ER = np.array([TISSUE_PROPERTIES[name][0] for name in TISSUE_NAMES])
_SIGMA = np.array([TISSUE_PROPERTIES[name][1] for name in TISSUE_NAMES])


@dataclass(frozen=True)
class BodyPhantom:
    grid: Grid2D
    tissue: np.ndarray
    epsilon_r: np.ndarray
    sigma: np.ndarray
    chi_real: np.ndarray
    chi_imag: np.ndarray
    support: np.ndarray
    metadata: dict


def _ellipse(X, Y, cx, cy, rx, ry, rotation=0.0):
    c, s = np.cos(rotation), np.sin(rotation)
    u = (X - cx) * c + (Y - cy) * s
    v = -(X - cx) * s + (Y - cy) * c
    return (u / rx) ** 2 + (v / ry) ** 2 <= 1.0


def _tissue_labels(X, Y):
    """Build the stylised torso slice. Positive y is anterior."""
    n = X.shape
    T = np.zeros(n, dtype=np.uint8)

    # Body wall: outer ellipse + skin / subcutaneous fat / muscle layers.
    body = _ellipse(X, Y, 0.0, 0.0, 160.0, 110.0)
    skin_inner = _ellipse(X, Y, 0.0, 0.0, 157.5, 107.5)
    fat_inner = _ellipse(X, Y, 0.0, 0.0, 141.0, 91.0)
    muscle_inner = _ellipse(X, Y, 0.0, 0.0, 128.0, 78.0)
    T[body] = TISSUE_ID["skin"]
    T[skin_inner] = TISSUE_ID["fat"]
    T[fat_inner] = TISSUE_ID["muscle"]
    T[muscle_inner] = TISSUE_ID["fat"]

    # Lungs and heart. The heart is slightly left of the midline and rotated.
    T[_ellipse(X, Y, 72.0, 2.0, 49.0, 65.0)] = TISSUE_ID["lung"]
    T[_ellipse(X, Y, -72.0, 2.0, 49.0, 65.0)] = TISSUE_ID["lung"]
    heart_rotation = np.deg2rad(-15.0)
    T[_ellipse(X, Y, -18.0, 10.0, 38.0, 30.0, heart_rotation)] = TISSUE_ID["heart_muscle"]
    T[_ellipse(X, Y, -14.0, 8.0, 21.0, 14.0, heart_rotation)] = TISSUE_ID["blood"]

    # Aorta and inferior vena cava.
    T[_ellipse(X, Y, 20.0, -24.0, 9.0, 9.0)] = TISSUE_ID["blood"]
    T[_ellipse(X, Y, -20.0, -27.0, 8.0, 8.0)] = TISSUE_ID["blood"]

    # Vertebral body: cortical shell and cancellous core.
    T[_ellipse(X, Y, 0.0, -50.0, 30.0, 22.0)] = TISSUE_ID["bone_cortical"]
    T[_ellipse(X, Y, 0.0, -50.0, 23.0, 15.0)] = TISSUE_ID["bone_cancellous"]

    # Ribs within the chest wall; each is a small cortical cored bone section.
    for deg in (25.0, 55.0, 125.0, 155.0, 205.0, 235.0, 305.0, 335.0):
        theta = np.deg2rad(deg)
        cx = 134.0 * np.cos(theta)
        cy = 84.0 * np.sin(theta)
        tangent = np.arctan2(84.0 * np.cos(theta), -134.0 * np.sin(theta))
        T[_ellipse(X, Y, cx, cy, 12.0, 5.5, tangent)] = TISSUE_ID["bone_cortical"]
        T[_ellipse(X, Y, cx, cy, 7.0, 2.8, tangent)] = TISSUE_ID["bone_cancellous"]

    # Sternum (anterior midline).
    T[_ellipse(X, Y, 0.0, 72.0, 20.0, 6.0)] = TISSUE_ID["bone_cortical"]
    T[_ellipse(X, Y, 0.0, 72.0, 15.0, 3.5)] = TISSUE_ID["bone_cancellous"]

    # A few pulmonary vessels.
    for cx, cy, radius in (
        (60.0, 30.0, 2.8), (85.0, 20.0, 2.2), (70.0, -30.0, 2.5),
        (-60.0, 30.0, 2.8), (-85.0, 20.0, 2.2), (-70.0, -30.0, 2.5),
    ):
        T[_ellipse(X, Y, cx, cy, radius, radius)] = TISSUE_ID["blood"]
    return T


def make_body_phantom(step_mm: float = TRUTH_STEP_MM,
                      radius_mm: float = TARGET_RADIUS_MM) -> BodyPhantom:
    grid = make_grid(step_mm, radius_mm)
    tissue = _tissue_labels(grid.X_mm, grid.Y_mm)
    tissue[np.hypot(grid.X_mm, grid.Y_mm) > radius_mm] = TISSUE_ID["air"]
    epsilon_r = _ER[tissue]
    sigma = _SIGMA[tissue]
    omega = 2.0 * np.pi * IT_IS_FREQUENCY_GHZ * 1e9
    chi_real = epsilon_r - 1.0
    chi_imag = sigma / (omega * EPS0_F_PER_M)
    support = tissue != TISSUE_ID["air"]
    counts = {name: int((tissue == i).sum()) for i, name in enumerate(TISSUE_NAMES)}
    metadata = {
        "type": "stylised anatomy-like torso slice; not a segmented patient image",
        "geometry": {
            "body_ellipse_semi_axes_mm": [160.0, 110.0],
            "skin_thickness_mm": 2.5,
            "fat_outer_semi_axes_mm": [157.5, 107.5],
            "fat_inner_semi_axes_mm": [141.0, 91.0],
            "muscle_inner_semi_axes_mm": [128.0, 78.0],
            "positive_y": "anterior",
            "heart": "ellipse (-18, 10) mm, semi-axes 38/30 mm, rotation -15 deg",
            "lungs": "ellipses (+/-72, 2) mm, semi-axes 49/65 mm",
            "spine": "vertebral body (0, -50) mm, semi-axes 30/22 mm",
            "ribs": "8 bone sections around the chest wall at R 25-335 deg",
        },
        "dielectric": {
            "frequency_ghz": IT_IS_FREQUENCY_GHZ,
            "source": "IT'IS Foundation/Gabriel tissue properties database",
            "source_url": IT_IS_URL,
            "tissues": {
                name: {"epsilon_r": prop[0], "sigma_s_per_m": prop[1]}
                for name, prop in TISSUE_PROPERTIES.items()
            },
            "loss_convention": "epsilon = eps_r + i*sigma/(omega*eps0), exp(-i*omega*t)",
        },
        "tissue_pixel_counts": counts,
        "support_pixels": int(support.sum()),
        "support_area_mm2": float(support.sum() * grid.pixel_area_mm2),
    }
    return BodyPhantom(
        grid, tissue, epsilon_r, sigma, chi_real, chi_imag, support, metadata
    )


def body_contrast_components(phantom: BodyPhantom):
    """Return the true (real, imaginary) contrast vectors inside the disk."""
    mask = phantom.grid.mask
    return phantom.chi_real[mask].astype(float), phantom.chi_imag[mask].astype(float)

