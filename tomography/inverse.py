"""Total-variation regularised Born reconstruction and metrics."""
import numpy as np
from scipy.optimize import minimize


def tv_value_and_gradient(image: np.ndarray, delta: float = 0.02):
    """Isotropic TV on a 2-D image, with forward differences and zero padding.

    The regulariser is the mean over image pixels of
    ``sqrt(dx^2 + dy^2 + delta^2)``. The small delta makes it smooth at flat
    regions and lets the inverse use a quasi-Newton optimiser.
    """
    dx = np.zeros_like(image, dtype=float)
    dy = np.zeros_like(image, dtype=float)
    dx[:, :-1] = image[:, 1:] - image[:, :-1]
    dy[:-1, :] = image[1:, :] - image[:-1, :]
    norm = np.sqrt(dx * dx + dy * dy + delta * delta)
    tv = float(norm.mean())

    gx = dx / norm
    gy = dy / norm
    grad = np.zeros_like(image, dtype=float)
    # Forward differences: dx[:, j] = x[:, j+1] - x[:, j].
    grad[:, :-1] -= gx[:, :-1]
    grad[:, 1:] += gx[:, :-1]
    grad[:-1, :] -= gy[:-1, :]
    grad[1:, :] += gy[:-1, :]
    return tv, grad / image.size


def reconstruct(layer, measured, lam: float, tv_delta: float = 0.02,
                x0=None, maxiter: int = 120, ftol: float = 0.0,
                gtol: float = 1e-10):
    """Reconstruct a non-negative real density map from S[f, tx, rx].

    The data term is 0.5 * mean(|H rho - d|^2), averaged over all ordered
    off-diagonal measurements. The TV term is the mean isotropic TV of the
    full image. A box constraint keeps the density in [0, 1].
    """
    mask = layer.grid.mask
    n_inside = int(mask.sum())
    if measured.shape != (layer.n_freq, layer.n_nodes, layer.n_nodes):
        raise ValueError("measured data has the wrong shape")
    if x0 is None:
        x0 = np.zeros(n_inside)
    else:
        x0 = np.asarray(x0, float)
        if x0.shape != (n_inside,):
            raise ValueError("x0 has the wrong shape")
    x0 = np.clip(x0, 0.0, 1.0)

    def objective(v):
        image = np.zeros(layer.grid.shape, dtype=float)
        image[mask] = v
        residual = layer.forward(v) - measured
        data_term = 0.5 * float(np.sum(np.abs(residual) ** 2)) / layer.n_data
        # H maps real density to complex fields; the real part is the gradient
        # with respect to a real variable.
        grad = np.real(layer.adjoint(residual)) / layer.n_data
        tv, gtv = tv_value_and_gradient(image, tv_delta)
        value = data_term + lam * tv
        grad = grad + lam * gtv[mask]
        return value, grad

    result = minimize(
        objective,
        x0,
        method="L-BFGS-B",
        jac=True,
        bounds=[(0.0, 1.0)] * n_inside,
        options=dict(maxiter=maxiter, maxcor=15, ftol=ftol, gtol=gtol, maxls=40),
    )
    image = np.zeros(layer.grid.shape, dtype=float)
    image[mask] = result.x
    return image, result


def reconstruct_general(layer, measured, lam: float, tv_delta: float = 0.02,
                        x0=None, maxiter: int = 120, ftol: float = 0.0,
                        gtol: float = 1e-10):
    """Real-density TV reconstruction for an arbitrary real-to-complex layer.

    The layer must expose ``grid``, ``forward`` and ``adjoint``; measured can
    have any shape accepted by the layer. The data term is averaged over every
    element of measured, and the TV is over the whole 80 x 80 image.
    """
    mask = layer.grid.mask
    n_inside = int(mask.sum())
    measured = np.asarray(measured)
    if layer.forward(np.zeros(n_inside)).shape != measured.shape:
        raise ValueError("measured data shape does not match the layer")
    if x0 is None:
        start = np.zeros(n_inside)
    else:
        start = np.asarray(x0, float)
        if start.shape != (n_inside,):
            raise ValueError("x0 has the wrong shape")
    start = np.clip(start, 0.0, 1.0)
    n_measurements = measured.size

    def objective(v):
        image = np.zeros(layer.grid.shape, dtype=float)
        image[mask] = v
        residual = layer.forward(v) - measured
        data_term = 0.5 * float(np.sum(np.abs(residual) ** 2)) / n_measurements
        grad = np.real(layer.adjoint(residual)) / n_measurements
        tv, gtv = tv_value_and_gradient(image, tv_delta)
        return data_term + lam * tv, grad + lam * gtv[mask]

    result = minimize(
        objective, start, method="L-BFGS-B", jac=True,
        bounds=[(0.0, 1.0)] * n_inside,
        options=dict(maxiter=maxiter, maxcor=15, ftol=ftol, gtol=gtol, maxls=40),
    )
    image = np.zeros(layer.grid.shape, dtype=float)
    image[mask] = result.x
    return image, result


def reconstruction_metrics(truth: np.ndarray, recon: np.ndarray,
                           truth_support: np.ndarray, disk_mask: np.ndarray):
    """Compare a real reconstruction with the truth on the target disk."""
    truth = np.asarray(truth, float)
    recon = np.asarray(recon, float)
    sel = disk_mask
    t = truth[sel]
    r = recon[sel]
    nrmse = float(np.linalg.norm(r - t) / np.linalg.norm(t))
    if np.std(t) == 0.0 or np.std(r) == 0.0:
        corr = 0.0
    else:
        corr = float(np.corrcoef(t, r)[0, 1])
    mae = float(np.mean(np.abs(r - t)))
    out = {
        "nrmse": nrmse,
        "nrmse_percent": 100.0 * nrmse,
        "pearson_r": corr,
        "mae_density": mae,
        "truth_peak": float(truth.max()),
        "recon_peak": float(recon.max()),
        "truth_mass": float(truth.sum()),
        "recon_mass": float(recon.sum()),
        "mass_relative_error": float(recon.sum() / truth.sum() - 1.0),
    }
    for threshold in (0.05, 0.10):
        pred = recon > threshold
        true_support = truth_support & sel
        inter = np.logical_and(pred, true_support).sum()
        union = np.logical_or(pred, true_support).sum()
        out[f"support_iou_at_{threshold:.2f}"] = float(inter / union)
        out[f"support_dice_at_{threshold:.2f}"] = float(
            2.0 * inter / (pred.sum() + true_support.sum())
        )
        out[f"support_precision_at_{threshold:.2f}"] = float(
            inter / max(pred.sum(), 1)
        )
        out[f"support_recall_at_{threshold:.2f}"] = float(
            inter / max(true_support.sum(), 1)
        )
    return out


def joint_tv_value_and_gradient(real_image: np.ndarray, imag_image: np.ndarray,
                                delta: float = 0.02):
    """Joint edge-preserving TV for two co-registered real images.

    The penalty is the mean of
    ``sqrt(dx_re^2 + dy_re^2 + dx_im^2 + dy_im^2 + delta^2)``.
    """
    dxr = np.zeros_like(real_image, dtype=float)
    dyr = np.zeros_like(real_image, dtype=float)
    dxi = np.zeros_like(imag_image, dtype=float)
    dyi = np.zeros_like(imag_image, dtype=float)
    dxr[:, :-1] = real_image[:, 1:] - real_image[:, :-1]
    dyr[:-1, :] = real_image[1:, :] - real_image[:-1, :]
    dxi[:, :-1] = imag_image[:, 1:] - imag_image[:, :-1]
    dyi[:-1, :] = imag_image[1:, :] - imag_image[:-1, :]
    norm = np.sqrt(dxr * dxr + dyr * dyr + dxi * dxi + dyi * dyi + delta * delta)
    tv = float(norm.mean())

    def divergence(dx, dy):
        out = np.zeros_like(dx, dtype=float)
        out[:, :-1] -= dx[:, :-1] / norm[:, :-1]
        out[:, 1:] += dx[:, :-1] / norm[:, :-1]
        out[:-1, :] -= dy[:-1, :] / norm[:-1, :]
        out[1:, :] += dy[:-1, :] / norm[:-1, :]
        return out / real_image.size

    return tv, divergence(dxr, dyr), divergence(dxi, dyi)


def reconstruct_complex(layer, measured, lam: float, scale_re: float = 50.0,
                        scale_im: float = 20.0, tv_delta: float = 0.02,
                        u_bounds=((0.0, 1.5), (0.0, 1.25)),
                        x0=None, maxiter: int = 200, ftol: float = 0.0,
                        gtol: float = 1e-10):
    """Reconstruct real and imaginary contrast maps with joint TV.

    The layer must be built with ``contrast_per_density=1``. Both maps are
    optimised as normalised variables (constants/real=scale_re,
    constants/imag=scale_im) so their TV penalties are comparable. The
    returned images are in physical contrast units.
    """
    mask = layer.grid.mask
    n_inside = int(mask.sum())
    if measured.shape != (layer.n_freq, layer.n_nodes, layer.n_nodes):
        raise ValueError("measured data has the wrong shape")
    if x0 is None:
        start = np.zeros(2 * n_inside)
    else:
        start = np.asarray(x0, float)
        if start.shape != (2 * n_inside,):
            raise ValueError("x0 has the wrong shape")
    start = np.clip(
        start,
        np.r_[np.full(n_inside, u_bounds[0][0]), np.full(n_inside, u_bounds[1][0])],
        np.r_[np.full(n_inside, u_bounds[0][1]), np.full(n_inside, u_bounds[1][1])],
    )
    off = ~np.eye(layer.n_nodes, dtype=bool)
    data_energy = float(np.mean(np.abs(measured[:, off]) ** 2))
    if data_energy == 0.0:
        data_energy = 1.0

    def objective(v):
        u_re, u_im = v[:n_inside], v[n_inside:]
        image_re = np.zeros(layer.grid.shape)
        image_im = np.zeros(layer.grid.shape)
        image_re[mask] = u_re
        image_im[mask] = u_im
        residual = layer.forward(scale_re * u_re + 1j * scale_im * u_im) - measured
        data_term = 0.5 * float(np.sum(np.abs(residual) ** 2)) / (
            layer.n_data * data_energy
        )
        adj = layer.adjoint(residual)
        grad_re = scale_re * np.real(adj) / (layer.n_data * data_energy)
        grad_im = scale_im * np.imag(adj) / (layer.n_data * data_energy)
        tv, gtv_re, gtv_im = joint_tv_value_and_gradient(
            image_re, image_im, tv_delta
        )
        value = data_term + lam * tv
        grad = np.r_[
            grad_re + lam * gtv_re[mask],
            grad_im + lam * gtv_im[mask],
        ]
        return value, grad

    result = minimize(
        objective,
        start,
        method="L-BFGS-B",
        jac=True,
        bounds=[u_bounds[0]] * n_inside + [u_bounds[1]] * n_inside,
        options=dict(maxiter=maxiter, maxcor=15, ftol=ftol, gtol=gtol, maxls=40),
    )
    image_re = np.zeros(layer.grid.shape)
    image_im = np.zeros(layer.grid.shape)
    image_re[mask] = scale_re * result.x[:n_inside]
    image_im[mask] = scale_im * result.x[n_inside:]
    return image_re, image_im, result


def dielectric_metrics(truth_eps_r: np.ndarray, truth_sigma: np.ndarray,
                       rec_eps_r: np.ndarray, rec_sigma: np.ndarray,
                       truth_support: np.ndarray, disk_mask: np.ndarray):
    """Metrics for a complex-permittivity body reconstruction."""
    sel = disk_mask
    t_eps = truth_eps_r[sel]
    r_eps = rec_eps_r[sel]
    t_sig = truth_sigma[sel]
    r_sig = rec_sigma[sel]
    out = {}
    for name, t, r in (("epsilon_r", t_eps, r_eps), ("sigma", t_sig, r_sig)):
        nrmse = float(np.linalg.norm(r - t) / np.linalg.norm(t))
        corr = float(np.corrcoef(t, r)[0, 1]) if np.std(t) and np.std(r) else 0.0
        out[name] = {
            "nrmse": nrmse,
            "nrmse_percent": 100.0 * nrmse,
            "pearson_r": corr,
            "mae": float(np.mean(np.abs(r - t))),
            "truth_min": float(t.min()),
            "truth_max": float(t.max()),
            "recon_min": float(r.min()),
            "recon_max": float(r.max()),
        }
    # A conservative air/body threshold: all modelled tissues are >= 10.8.
    pred = rec_eps_r > 2.0
    true_support = truth_support & sel
    inter = np.logical_and(pred, true_support).sum()
    union = np.logical_or(pred, true_support).sum()
    out["support_iou_eps_gt_2"] = float(inter / union)
    out["support_dice_eps_gt_2"] = float(
        2.0 * inter / (pred.sum() + true_support.sum())
    )
    out["support_precision_eps_gt_2"] = float(inter / max(pred.sum(), 1))
    out["support_recall_eps_gt_2"] = float(inter / max(true_support.sum(), 1))
    return out
