"""First-order 2-D scalar Born forward model for the A1b ring layer.

Each module radiates a unit line-source field in a homogeneous background.
The operator maps a per-pixel contrast x(r) to the scattered field. x may be
real density with a fixed real scaling ``contrast_per_density``, or a complex
relative-permittivity/conductivity contrast when that scale is 1. The measured
off-diagonal total field is the empty direct field plus the Born scattered
field. All TX/RX pairs are ordered.
"""
import numpy as np
from scipy.special import hankel1

from .geometry import (
    C_MM_GHZ,
    CONTRAST_PER_DENSITY,
    FREQUENCIES_GHZ,
    Grid2D,
    ring_nodes,
)


def wavenumber(freq_ghz: float) -> float:
    return 2.0 * np.pi * freq_ghz / C_MM_GHZ


def green_matrix(freq_ghz: float, receivers_mm: np.ndarray,
                 sources_mm: np.ndarray) -> np.ndarray:
    """Free-space 2-D scalar Green function, rows=receivers, columns=sources."""
    k = wavenumber(freq_ghz)
    dx = receivers_mm[:, 0, None] - sources_mm[None, :, 0]
    dy = receivers_mm[:, 1, None] - sources_mm[None, :, 1]
    r = np.hypot(dx, dy)
    return (1.0 / (4.0j)) * hankel1(0, k * r)


def direct_transfer(freqs_ghz=FREQUENCIES_GHZ, nodes_mm=None) -> np.ndarray:
    """Empty-ring field S[f, tx, rx], with self-channels left at zero."""
    if nodes_mm is None:
        nodes_mm, _ = ring_nodes()
    out = np.empty((len(freqs_ghz), len(nodes_mm), len(nodes_mm)), complex)
    for fi, freq in enumerate(freqs_ghz):
        # Rows are receivers, columns transmitters; transpose to [tx, rx].
        G = green_matrix(freq, nodes_mm, nodes_mm).T
        np.fill_diagonal(G, 0.0)
        out[fi] = G
    return out


def forward_contrast_streaming(grid: Grid2D, nodes_mm, freqs_ghz,
                               contrast: np.ndarray,
                               contrast_per_density: float = 1.0) -> np.ndarray:
    """Compute Born scatter without retaining all Green matrices.

    This is for large frequency plans (hundreds of tones) and the 2.5 mm
    truth grid, where caching every 48 x M Green matrix would be memory-heavy.
    """
    freqs_ghz = np.asarray(freqs_ghz, float)
    x = np.asarray(contrast)
    if x.shape != (grid.n_inside,):
        raise ValueError(f"expected contrast of shape {(grid.n_inside,)}, got {x.shape}")
    out = np.empty((len(freqs_ghz), len(nodes_mm), len(nodes_mm)), complex)
    for fi, freq in enumerate(freqs_ghz):
        G = green_matrix(freq, nodes_mm, grid.points_mm)
        k = wavenumber(freq)
        c = contrast_per_density * k * k * grid.pixel_area_mm2
        out[fi] = c * ((G * x[None, :]) @ G.T)
        np.fill_diagonal(out[fi], 0.0)
    return out


class BornLayer:
    """Linearised operator mapping a density or complex contrast to fields."""

    def __init__(self, grid: Grid2D, nodes_mm=None, freqs_ghz=FREQUENCIES_GHZ,
                 contrast_per_density: float = CONTRAST_PER_DENSITY):
        self.grid = grid
        self.nodes_mm, self.angles_rad = ring_nodes() if nodes_mm is None else (
            np.asarray(nodes_mm, float), np.arctan2(nodes_mm[:, 1], nodes_mm[:, 0])
        )
        self.freqs_ghz = np.asarray(freqs_ghz, float)
        self.contrast_per_density = float(contrast_per_density)
        self.n_nodes = len(self.nodes_mm)
        self.n_freq = len(self.freqs_ghz)
        self.n_inside = grid.n_inside
        self.n_data = self.n_freq * self.n_nodes * (self.n_nodes - 1)
        self.G = []
        self._GcT = []
        self.coeffs = []
        for freq in self.freqs_ghz:
            G = green_matrix(freq, self.nodes_mm, grid.points_mm)
            k = wavenumber(freq)
            self.G.append(G)
            self._GcT.append(G.conj().T)
            self.coeffs.append(
                self.contrast_per_density * k * k * grid.pixel_area_mm2
            )
        self.coeffs = np.asarray(self.coeffs)

    def forward(self, density: np.ndarray) -> np.ndarray:
        """Return scattered S[f, tx, rx] for a vector inside the mask.

        A real input keeps its previous meaning (density times
        ``contrast_per_density``). A complex input is a complex contrast map
        scaled by ``contrast_per_density``; use a scale of 1 for the true
        permittivity/conductivity contrast.
        """
        x = np.asarray(density)
        if x.shape != (self.n_inside,):
            raise ValueError(f"expected density of shape {(self.n_inside,)}, got {x.shape}")
        out = np.empty((self.n_freq, self.n_nodes, self.n_nodes), complex)
        for fi, (G, c) in enumerate(zip(self.G, self.coeffs)):
            out[fi] = c * ((G * x[None, :]) @ G.T)
            np.fill_diagonal(out[fi], 0.0)
        return out

    def adjoint(self, field: np.ndarray) -> np.ndarray:
        """Adjoint of the Born operator, returning a complex vector."""
        y = np.asarray(field, complex)
        if y.shape != (self.n_freq, self.n_nodes, self.n_nodes):
            raise ValueError("field has wrong shape")
        # The forward operator zeroes the TX=RX diagonal, so that component
        # has no counterpart in the adjoint. Without this the adjoint is only
        # correct for the usual data with an exactly zero diagonal.
        y = y.copy()
        y[:, np.arange(self.n_nodes), np.arange(self.n_nodes)] = 0.0
        out = np.zeros(self.n_inside, complex)
        for fi, (GcT, c) in enumerate(zip(self._GcT, self.coeffs)):
            # adjoint vector = conj(c) sum_{tx,rx} G[tx,m]* y[tx,rx] G[rx,m]*
            z = GcT @ y[fi]
            out += np.conj(c) * (z * GcT).sum(axis=1)
        return out


def make_measurements(layer: BornLayer, density: np.ndarray,
                      snr_db: float = 20.0, amplitude_error_std: float = 0.005,
                      phase_error_std_deg: float = 0.5, noise_seed: int = 20261228,
                      calibration_seed: int = 20261229):
    """Create ideal and noisy empty/loaded measurements.

    Noise is specified relative to the RMS scattered field. Static per-port
    calibration errors are applied to both the empty and loaded fields. The
    reference (empty) dataset contains the calibration errors but no random
    receiver noise; the noisy loaded dataset adds complex Gaussian noise to
    the scattered field.
    """
    scattered = layer.forward(density)
    empty = direct_transfer(layer.freqs_ghz, layer.nodes_mm)

    rng_noise = np.random.default_rng(noise_seed)
    rng_cal = np.random.default_rng(calibration_seed)
    off_diag = ~np.eye(layer.n_nodes, dtype=bool)
    rms = np.sqrt(np.mean(np.abs(scattered[:, off_diag]) ** 2))
    sigma = rms / (10.0 ** (snr_db / 20.0))

    amp = 1.0 + amplitude_error_std * rng_cal.standard_normal(
        (layer.n_freq, layer.n_nodes)
    )
    phase = np.deg2rad(phase_error_std_deg) * rng_cal.standard_normal(
        (layer.n_freq, layer.n_nodes)
    )
    calibration = amp * np.exp(1j * phase)
    # Data axes are [TX, RX].
    cal_pair = calibration[:, :, None] * calibration[:, None, :]
    empty_cal = empty * cal_pair
    scattered_cal = scattered * cal_pair

    noise = (rng_noise.standard_normal(scattered.shape)
             + 1j * rng_noise.standard_normal(scattered.shape)) * sigma / np.sqrt(2.0)
    noise[:, ~off_diag] = 0.0
    scattered_noisy = scattered_cal + noise
    empty_noisy = empty_cal
    loaded_ideal = empty + scattered
    loaded_noisy = empty_noisy + scattered_noisy
    return dict(
        empty_ideal=empty,
        loaded_ideal=loaded_ideal,
        empty_noisy=empty_noisy,
        loaded_noisy=loaded_noisy,
        scatter_ideal=scattered,
        scatter_noisy=scattered_noisy,
        noise=noise,
        calibration=calibration,
        noise_sigma=float(sigma),
        scatter_rms=float(rms),
        amp_error_std=float(amplitude_error_std),
        phase_error_std_deg=float(phase_error_std_deg),
        snr_db=float(snr_db),
    )


def perturb_measurements(scattered: np.ndarray, empty: np.ndarray,
                         snr_db: float = 20.0,
                         amplitude_error_std: float = 0.005,
                         phase_error_std_deg: float = 0.5,
                         noise_seed: int = 20261228,
                         calibration_seed: int = 20261229):
    """Apply the A5 calibration/noise model to already-computed fields."""
    scattered = np.asarray(scattered, complex)
    empty = np.asarray(empty, complex)
    if scattered.shape != empty.shape:
        raise ValueError("scattered and empty fields must have the same shape")
    n_freq, n_tx, n_rx = scattered.shape
    if n_tx != n_rx:
        raise ValueError("this helper assumes a square port set")
    off_diag = ~np.eye(n_tx, dtype=bool)
    rms = float(np.sqrt(np.mean(np.abs(scattered[:, off_diag]) ** 2)))
    sigma = rms / (10.0 ** (snr_db / 20.0))
    rng_cal = np.random.default_rng(calibration_seed)
    rng_noise = np.random.default_rng(noise_seed)
    amp = 1.0 + amplitude_error_std * rng_cal.standard_normal((n_freq, n_tx))
    phase = np.deg2rad(phase_error_std_deg) * rng_cal.standard_normal((n_freq, n_tx))
    calibration = amp * np.exp(1j * phase)
    cal_pair = calibration[:, :, None] * calibration[:, None, :]
    empty_cal = empty * cal_pair
    scattered_cal = scattered * cal_pair
    noise = (
        rng_noise.standard_normal(scattered.shape)
        + 1j * rng_noise.standard_normal(scattered.shape)
    ) * sigma / np.sqrt(2.0)
    noise[:, ~off_diag] = 0.0
    scattered_noisy = scattered_cal + noise
    return dict(
        empty_noisy=empty_cal,
        loaded_noisy=empty_cal + scattered_noisy,
        scatter_noisy=scattered_noisy,
        calibration=calibration,
        noise=noise,
        noise_sigma=sigma,
        scatter_rms=rms,
    )


def make_multicapture_measurements(
        layer: BornLayer, contrast: np.ndarray, n_captures: int = 8,
        snr_db: float = 20.0, amplitude_error_std: float = 0.005,
        phase_error_std_deg: float = 0.5, drift_amplitude_std: float = 0.02,
        drift_phase_std_deg: float = 2.0, calibration_seed: int = 20261229,
        drift_seed: int = 20261230, noise_seed: int = 20261228):
    """Generate repeated paired empty/loaded captures.

    Each capture has a common per-frequency complex drift applied to its empty
    and loaded fields, independent receiver noise on both fields, and a
    static per-port gain/phase calibration error shared by all captures. The
    empty measurements can therefore be used for direct-field nulling and
    capture-to-capture drift estimation. Data axes are
    ``[capture, frequency, TX, RX]``.
    """
    if n_captures < 1:
        raise ValueError("n_captures must be at least one")
    scattered = layer.forward(contrast)
    empty = direct_transfer(layer.freqs_ghz, layer.nodes_mm)
    off_diag = ~np.eye(layer.n_nodes, dtype=bool)
    rms = np.sqrt(np.mean(np.abs(scattered[:, off_diag]) ** 2))
    sigma = rms / (10.0 ** (snr_db / 20.0))
    shape = (layer.n_freq, layer.n_nodes, layer.n_nodes)

    rng_cal = np.random.default_rng(calibration_seed)
    amp = 1.0 + amplitude_error_std * rng_cal.standard_normal(
        (layer.n_freq, layer.n_nodes)
    )
    phase = np.deg2rad(phase_error_std_deg) * rng_cal.standard_normal(
        (layer.n_freq, layer.n_nodes)
    )
    calibration = amp * np.exp(1j * phase)
    cal_pair = calibration[:, :, None] * calibration[:, None, :]
    empty_cal = empty * cal_pair
    scattered_cal = scattered * cal_pair

    rng_drift = np.random.default_rng(drift_seed)
    drift = (
        (1.0 + drift_amplitude_std * rng_drift.standard_normal((n_captures, layer.n_freq)))
        * np.exp(1j * np.deg2rad(drift_phase_std_deg)
                 * rng_drift.standard_normal((n_captures, layer.n_freq)))
    )
    rng_noise = np.random.default_rng(noise_seed)
    empty_captures = np.empty((n_captures,) + shape, complex)
    loaded_captures = np.empty((n_captures,) + shape, complex)
    for c in range(n_captures):
        noise_empty = (
            rng_noise.standard_normal(shape)
            + 1j * rng_noise.standard_normal(shape)
        ) * sigma / np.sqrt(2.0)
        noise_loaded = (
            rng_noise.standard_normal(shape)
            + 1j * rng_noise.standard_normal(shape)
        ) * sigma / np.sqrt(2.0)
        noise_empty[:, ~off_diag] = 0.0
        noise_loaded[:, ~off_diag] = 0.0
        drift_c = drift[c, :, None, None]
        empty_captures[c] = drift_c * empty_cal + noise_empty
        loaded_captures[c] = drift_c * (empty_cal + scattered_cal) + noise_loaded
    return dict(
        empty_captures=empty_captures,
        loaded_captures=loaded_captures,
        empty_ideal=empty,
        loaded_ideal=empty + scattered,
        scatter_ideal=scattered,
        calibration=calibration,
        drift=drift,
        noise_sigma=float(sigma),
        scatter_rms=float(rms),
        snr_db=float(snr_db),
        n_captures=int(n_captures),
        drift_amplitude_std=float(drift_amplitude_std),
        drift_phase_std_deg=float(drift_phase_std_deg),
        amplitude_error_std=float(amplitude_error_std),
        phase_error_std_deg=float(phase_error_std_deg),
        calibration_seed=int(calibration_seed),
        drift_seed=int(drift_seed),
        noise_seed=int(noise_seed),
    )


def null_correct_and_drift_correct(empty_captures, loaded_captures):
    """Use empty captures for nulling, common-drift correction and averaging.

    The per-capture, per-frequency scalar drift is estimated by a least-squares
    fit of the capture's empty field to the mean empty field. Both fields are
    divided by that relative drift before averaging. A final mean empty field
    is subtracted from the mean loaded field. The common mean drift remains
    (there is no absolute reference in this processing), but relative drift is
    removed.
    """
    empty = np.asarray(empty_captures)
    loaded = np.asarray(loaded_captures)
    if empty.shape != loaded.shape:
        raise ValueError("empty and loaded captures must have matching shapes")
    n_captures, n_freq, n_nodes, _ = empty.shape
    empty_mean = empty.mean(axis=0)
    drift_est = np.ones((n_captures, n_freq), complex)
    off = ~np.eye(n_nodes, dtype=bool)
    for f in range(n_freq):
        reference = empty_mean[f][off]
        denom = np.vdot(reference, reference)
        for c in range(n_captures):
            drift_est[c, f] = np.vdot(reference, empty[c, f][off]) / denom
    empty_corrected = empty / drift_est[:, :, None, None]
    loaded_corrected = loaded / drift_est[:, :, None, None]
    empty_avg = empty_corrected.mean(axis=0)
    loaded_avg = loaded_corrected.mean(axis=0)
    nulled_avg = loaded_avg - empty_avg
    # Diagnostics estimated from empty repeat residuals. Residuals around the
    # mean have variance (R-1)/R times the per-capture noise variance, so undo
    # that factor to make this an estimate of a single capture's noise.
    empty_residuals = empty_corrected - empty_avg[None, ...]
    noise_variance = float(np.mean(np.abs(empty_residuals) ** 2))
    if n_captures > 1:
        noise_variance *= n_captures / (n_captures - 1.0)
    noise_est = float(np.sqrt(noise_variance))
    return dict(
        empty_corrected=empty_corrected,
        loaded_corrected=loaded_corrected,
        empty_mean=empty_avg,
        loaded_mean=loaded_avg,
        nulled=nulled_avg,
        drift_estimate=drift_est,
        empty_noise_estimate=noise_est,
    )
