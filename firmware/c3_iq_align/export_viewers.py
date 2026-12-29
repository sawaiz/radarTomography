"""Write the desktop and Vision Pro C3 viewers from one session payload."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DESKTOP = ROOT / "apps" / "c3_desktop" / "index.html"
VISION = ROOT / "apps" / "c3_vision" / "index.html"
MARKER = "<!-- C3_SESSION -->"


def _decimate_max(values: np.ndarray, bins: int) -> np.ndarray:
    if len(values) <= bins:
        return values
    edges = np.linspace(0, len(values), bins + 1).astype(int)
    out = np.empty(bins)
    for i in range(bins):
        chunk = values[edges[i]:edges[i + 1]]
        out[i] = chunk.max() if len(chunk) else values[min(edges[i], len(values) - 1)]
    return out


def _decimate_edge(values: np.ndarray, bins: int) -> np.ndarray:
    if len(values) <= bins:
        return values
    idx = np.linspace(0, len(values) - 1, bins).astype(int)
    return values[idx]


def viewer_payload(analyzed: list[dict], report: dict, acceptance: dict, txrx: dict | None) -> dict:
    nodes = []
    for item in analyzed:
        z = item["_z"]
        step = max(1, len(z) // 700)
        const = z[::step]
        freqs = np.asarray(item["_f"], dtype=float)
        mag = np.asarray(item["_mag"], dtype=float)
        f_out = _decimate_edge(freqs, 480)
        db_out = _decimate_max(mag, 480)
        phase = None
        if item["_t"] is not None and item["estimator"] and item["estimator"].get("ok"):
            t_us = np.asarray(item["_t"], dtype=float)
            ph = np.asarray(item["_ph"], dtype=float)
            df = item["estimator"]["freq_offset_hz"]
            fit = ph[0] + 2.0 * np.pi * df * (t_us - t_us[0]) * 1e-6
            fit = fit + np.mean(ph - fit)
            phase = {
                "t_us": [round(float(v), 4) for v in t_us],
                "deg": [round(float(v), 4) for v in np.degrees(ph - ph[0])],
                "fit_deg": [round(float(v), 4) for v in np.degrees(fit - ph[0])],
            }
        est = item.get("estimator") or {}
        rms = est.get("phase_rms_rad")
        nodes.append({
            "label": item["label"],
            "source": item["source"],
            "port": item["port"],
            "rate_msps": item["rate_msps"],
            "gain_index": item["gain_index"],
            "gain_changes": item["gain_changes"],
            "clipped_samples": item["clipped_samples"],
            "dc_i": item["dc_i_counts"],
            "dc_q": item["dc_q_counts"],
            "rms": item["rms_counts"],
            "peak": item["peak_counts"],
            "irr_db": item["irr_db"],
            "pilot_dbfs": item["pilot_dbfs"],
            "image_dbfs": item["image_dbfs"],
            "snr_db": None if est.get("snr_db") is None else round(float(est["snr_db"]), 3),
            "clock_ppm": None if est.get("clock_scale_ppm") is None else round(float(est["clock_scale_ppm"]), 6),
            "freq_offset_hz": None if est.get("freq_offset_hz") is None else round(float(est["freq_offset_hz"]), 3),
            "phase_rms_deg": None if rms is None else round(float(np.degrees(rms)), 4),
            "truth_ppm": (item.get("demo_truth") or {}).get("clock_ppm"),
            "constellation": [[round(float(np.real(v)), 2), round(float(np.imag(v)), 2)] for v in const],
            "spectrum": {
                "f_mhz": [round(float(v), 5) for v in f_out],
                "dbfs": [round(float(v), 2) for v in db_out],
            },
            "phase": phase,
        })
    return {
        "source": report.get("source"),
        "simulated": report.get("source") == "SIMULATED DEMO DATA",
        "pairwise": report.get("pairwise", []),
        "acceptance": acceptance,
        "txrx": txrx,
        "nodes": nodes,
    }


def _inject(path: Path, payload: dict) -> None:
    text = path.read_text()
    start = text.find(MARKER)
    end = text.find(MARKER, start + len(MARKER))
    if start < 0 or end < 0:
        raise RuntimeError(f"{path} is missing the session markers")
    blob = json.dumps(payload, separators=(",", ":")).replace("</", "<\\/")
    path.write_text(text[:start + len(MARKER)] + "\n" + blob + "\n" + text[end:])


def export_session(session: Path, analyzed: list[dict], report: dict,
                   acceptance: dict, txrx: dict | None) -> dict:
    payload = viewer_payload(analyzed, report, acceptance, txrx)
    (session / "viewer.json").write_text(json.dumps(payload) + "\n")
    _inject(DESKTOP, payload)
    _inject(VISION, payload)
    return payload
