"""Score a C3 bench session against the bring-up gates.

The gates check that a capture is usable for phase work. They are not an
imaging specification. A session passes only when every capture passes.

Triangle closure of three clock estimates is an algebraic identity and is
not a gate. The clock-identity gate recomputes ppm from the fitted frequency
with the shared-reference formula and requires the reported ppm to match.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

# Bring-up limits. Healthy demo captures sit well inside these.
SNR_DB_MIN = 12.0
IRR_DB_MIN = 20.0
PHASE_RMS_DEG_MAX = 2.0
PEAK_COUNTS_MAX = 450.0
DC_COUNTS_MAX = 40.0
CLOCK_IDENTITY_PPM = 0.02
TRUTH_PPM_MAX = 0.05
TXRX_PHASE_DEG_MAX = 2.0
REPEAT_PPM_STD_MAX = 0.5


def expected_ppm(freq_offset_hz: float, pilot_rf_hz: float) -> float:
    return 1e6 * (-freq_offset_hz / (pilot_rf_hz + freq_offset_hz))


def _gate(name: str, ok: bool, detail: str, scope: str) -> dict:
    return {"name": name, "scope": scope, "pass": bool(ok), "detail": detail}


def score_capture(capture: dict) -> list[dict]:
    label = capture.get("label", "node")
    est = capture.get("estimator") or {}
    gates = [
        _gate("no_clip", capture.get("clipped_samples", 1) == 0 and not est.get("clipped"),
              f"clipped_samples={capture.get('clipped_samples')}", label),
        _gate("gain_fixed", capture.get("gain_index") is not None and capture.get("gain_changes", 1) == 0 and not est.get("gain_changed"),
              f"gain_changes={capture.get('gain_changes')} gain={capture.get('gain_index')}", label),
        _gate("headroom", capture.get("peak_counts", 999) <= PEAK_COUNTS_MAX,
              f"peak={capture.get('peak_counts')} counts, limit {PEAK_COUNTS_MAX:.0f}", label),
        _gate("dc_offset", abs(capture.get("dc_i_counts", 99)) <= DC_COUNTS_MAX
              and abs(capture.get("dc_q_counts", 99)) <= DC_COUNTS_MAX,
              f"DC=({capture.get('dc_i_counts')}, {capture.get('dc_q_counts')})", label),
    ]
    if capture.get("pilot_hz"):
        gates.append(_gate(
            "estimator_ok", bool(est.get("ok")) and not est.get("alias_suspect"),
            f"status={est.get('status')}", label,
        ))
        snr = est.get("snr_db")
        gates.append(_gate("snr", snr is not None and snr >= SNR_DB_MIN,
                           f"snr_db={snr} limit {SNR_DB_MIN}", label))
        irr = capture.get("irr_db")
        gates.append(_gate("image_rejection", irr is not None and irr >= IRR_DB_MIN,
                           f"irr_db={irr} limit {IRR_DB_MIN}", label))
        rms = est.get("phase_rms_rad")
        rms_deg = None if rms is None else math.degrees(rms)
        gates.append(_gate(
            "phase_rms",
            rms_deg is not None and rms_deg <= PHASE_RMS_DEG_MAX,
            f"phase_rms_deg={None if rms_deg is None else round(rms_deg, 4)} limit {PHASE_RMS_DEG_MAX}",
            label,
        ))
        rf = capture.get("pilot_rf_hz")
        df = est.get("freq_offset_hz")
        ppm = est.get("clock_scale_ppm")
        if rf and df is not None and ppm is not None and rf + df > 0:
            ident = abs(ppm - expected_ppm(df, rf))
            gates.append(_gate(
                "clock_identity", ident <= CLOCK_IDENTITY_PPM,
                f"|reported-formula|={ident:.3e} ppm", label,
            ))
        else:
            gates.append(_gate("clock_identity", False, "missing pilot RF or fit", label))
        truth = (capture.get("demo_truth") or {}).get("clock_ppm")
        if truth is not None and ppm is not None:
            err = abs(ppm - truth)
            gates.append(_gate(
                "demo_truth", err <= TRUTH_PPM_MAX,
                f"estimate {ppm:.6f} ppm, planted {truth} ppm, |err|={err:.4f}", label,
            ))
    return gates


def score_txrx(txrx: dict | None) -> list[dict]:
    if not txrx:
        return []
    planted = txrx.get("planted_jump_deg")
    measured = txrx.get("delta_phase_deg")
    ok = bool(txrx.get("ok"))
    gates = [_gate("txrx_estimator", ok, f"status={txrx.get('status')}", "txrx")]
    if planted is not None and measured is not None:
        err = abs((measured - planted + 180.0) % 360.0 - 180.0)
        gates.append(_gate(
            "txrx_jump", ok and err <= TXRX_PHASE_DEG_MAX,
            f"measured {measured:.3f} deg, planted {planted} deg, |err|={err:.3f}",
            "txrx",
        ))
    drift = txrx.get("freq_drift_hz")
    if drift is not None:
        gates.append(_gate("txrx_drift", abs(drift) <= 50.0,
                           f"post-pre frequency drift {drift:.2f} Hz", "txrx"))
    return gates


def score_report(report: dict, txrx: dict | None = None) -> dict:
    gates: list[dict] = []
    for capture in report.get("captures", []):
        gates.extend(score_capture(capture))
    gates.extend(score_txrx(txrx if txrx is not None else report.get("txrx")))
    failed = [g for g in gates if not g["pass"]]
    return {
        "pass": not failed and bool(gates),
        "n_gates": len(gates),
        "n_failed": len(failed),
        "gates": gates,
        "note": (
            "Triangle closure of the three clock estimates is algebraically zero. "
            "clock_identity checks the shared-reference formula instead."
        ),
    }


def score_repeats(round_reports: list[dict]) -> dict:
    """Compare clock ppm across sequential rounds of the same nodes."""
    by_label: dict[str, list[float]] = {}
    for report in round_reports:
        for capture in report.get("captures", []):
            est = capture.get("estimator") or {}
            ppm = est.get("clock_scale_ppm")
            if ppm is None:
                continue
            by_label.setdefault(capture["label"], []).append(float(ppm))
    nodes = []
    failed = False
    for label, values in by_label.items():
        if len(values) < 2:
            continue
        mean = sum(values) / len(values)
        var = sum((v - mean) ** 2 for v in values) / (len(values) - 1)
        std = math.sqrt(var)
        ok = std <= REPEAT_PPM_STD_MAX
        failed = failed or not ok
        nodes.append({
            "label": label,
            "n": len(values),
            "mean_ppm": mean,
            "std_ppm": std,
            "span_ppm": max(values) - min(values),
            "pass": ok,
            "limit_std_ppm": REPEAT_PPM_STD_MAX,
        })
    return {"pass": not failed, "nodes": nodes}


def load_txrx(session: Path) -> dict | None:
    path = session / "txrx_observer.json"
    if not path.exists():
        return None
    return json.loads(path.read_text())


def write_acceptance(session: Path, report: dict, txrx: dict | None = None) -> dict:
    acceptance = score_report(report, txrx)
    (session / "acceptance.json").write_text(json.dumps(acceptance, indent=2) + "\n")
    return acceptance
