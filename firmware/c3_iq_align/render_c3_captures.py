"""Render real (or demo) ESP32-C3 raw I/Q USB captures into a diagnostic dashboard.

Reads one or more (<prefix>.raw + <prefix>.json) capture pairs from a session
directory (or explicit file prefixes). For every board it computes:
  * DC offset (I, Q counts), RMS, peak, clipping count, gain index & changes
  * Hann-windowed FFT spectrum (dBFS) centered on the tuned LO
  * Image Rejection Ratio (IRR, dB) around -f_pilot when a pilot is present
  * Compiled C estimator (`sawaiz_iq_align.c`) fit: phase, df, clock ppm,
    phase RMS (deg & equivalent ps at pilot RF), and SNR (dB)

For 2 or 3 boards it also computes pairwise relative clock offsets (ppm / Hz)
and the 3-board clock triangle closure residual.

Usage:
  .venv/bin/python firmware/c3_iq_align/render_c3_captures.py results/c3_bench/session_dir
  .venv/bin/python firmware/c3_iq_align/render_c3_captures.py nodeA.json nodeB.json nodeC.json --out dash.png
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import tempfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
CORE = HERE / "main" / "common" / "sawaiz_iq_align.c"
CLI = HERE / "tools" / "align_cli.c"
FULL_SCALE = 512.0


def decode_raw_words(raw_path: Path):
    """Return (words_u32, z_complex_f64, gain_bytes, clipped_count)."""
    words = np.fromfile(raw_path, dtype="<u4")
    if words.size == 0:
        raise ValueError(f"empty raw file: {raw_path}")

    def s10(x):
        v = x.astype(np.int32) & 0x3FF
        return (v ^ 512) - 512

    i = s10(words).astype(np.float64)
    q_wire = s10(words >> 10).astype(np.float64)
    z = i - 1j * q_wire  # Standard I/Q convention: wire carries (I, -Q).
    gains = ((words >> 20) & 0xFF).astype(np.uint8)
    clipped = int(np.count_nonzero((np.abs(i) >= 511.0) | (i <= -512.0) | (np.imag(z) <= -512.0) | (np.imag(z) >= 511.0)))
    return words, z, gains, clipped


def compile_align_cli(tmpdir: Path) -> Path | None:
    if not (CORE.exists() and CLI.exists()):
        return None
    binary = tmpdir / "align_cli"
    proc = subprocess.run(
        ["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
         "-I" + str(CORE.parent), str(CORE), str(CLI), "-lm", "-o", str(binary)],
        capture_output=True, text=True,
    )
    return binary if proc.returncode == 0 else None


def run_c_estimator(binary: Path | None, raw_path: Path, fs_hz: float,
                    pilot_hz: float, pilot_rf_hz: float) -> dict | None:
    if binary is None or not pilot_hz or not pilot_rf_hz:
        return None
    proc = subprocess.run(
        [str(binary), str(fs_hz), str(pilot_hz), str(pilot_rf_hz), str(raw_path)],
        capture_output=True, text=True,
    )
    if proc.stdout.strip():
        try:
            return json.loads(proc.stdout)
        except json.JSONDecodeError:
            return None
    return None


def spectrum_dbfs(z: np.ndarray, fs_hz: float):
    zc = z - np.mean(z)
    win = np.hanning(len(zc))
    win_gain = np.sum(win)  # complex exponential A*exp(jwt) puts all amplitude in one bin
    spec = np.fft.fftshift(np.fft.fft(zc * win)) / (win_gain * FULL_SCALE)
    freqs_mhz = np.fft.fftshift(np.fft.fftfreq(len(zc), d=1.0 / fs_hz)) / 1e6
    mag_db = 20.0 * np.log10(np.maximum(np.abs(spec), 1e-6))
    return freqs_mhz, mag_db


def image_rejection_db(freqs_mhz: np.ndarray, mag_db: np.ndarray, pilot_hz: float | None):
    if not pilot_hz:
        return None, None, None
    fp = pilot_hz / 1e6
    bw = 0.15  # search +/-150 kHz around nominal pilot & mirror image
    pos_mask = np.abs(freqs_mhz - fp) <= bw
    neg_mask = np.abs(freqs_mhz + fp) <= bw
    if not pos_mask.any() or not neg_mask.any():
        return None, None, None
    pk_pos = float(mag_db[pos_mask].max())
    pk_neg = float(mag_db[neg_mask].max())
    f_pk = float(freqs_mhz[pos_mask][np.argmax(mag_db[pos_mask])])
    return pk_pos, pk_neg, pk_pos - pk_neg


def block_phase_series(z: np.ndarray, fs_hz: float, pilot_hz: float):
    """Compute ~4 us block phases relative to nominal pilot for plotting."""
    zc = z - np.mean(z)
    b = max(32, min(int(round(fs_hz * 4e-6)), len(zc) // 16))
    n_blocks = len(zc) // b
    if n_blocks < 4:
        return None, None
    t_all = np.arange(n_blocks * b) / fs_hz
    demod = (zc[:n_blocks * b] * np.exp(-1j * 2.0 * np.pi * pilot_hz * t_all)).reshape(n_blocks, b)
    ph = np.unwrap(np.angle(demod.sum(axis=1)))
    t_blk = (np.arange(n_blocks) * b + 0.5 * (b - 1)) / fs_hz
    return t_blk * 1e6, ph


def load_session(inputs: list[Path]) -> list[tuple[str, dict, Path]]:
    json_files: list[Path] = []
    skip = {"report.json", "acceptance.json", "viewer.json", "stability.json", "txrx_observer.json"}
    for p in inputs:
        if p.is_dir():
            json_files.extend(sorted(f for f in p.glob("*.json") if f.name not in skip))
        elif p.suffix == ".json":
            json_files.append(p)
        elif p.suffix == ".raw":
            j = p.with_suffix(".json")
            if j.exists():
                json_files.append(j)
    records = []
    for jf in json_files:
        meta = json.loads(jf.read_text())
        if str(meta.get("format", "")).startswith("SAWAIZ_C3_TXRX"):
            continue
        raw_name = meta.get("raw_file")
        raw_path = (jf.parent / raw_name) if raw_name else jf.with_suffix(".raw")
        if not raw_path.exists():
            continue
        records.append((jf.stem, meta, raw_path))
    if not records:
        raise FileNotFoundError(f"no valid .raw/.json capture pairs found in {inputs}")
    return records


def render(inputs: list[Path], out_png: Path | None = None, out_json: Path | None = None,
           export_viewers: bool = False) -> dict:
    records = load_session(inputs)
    base_dir = inputs[0] if (len(inputs) == 1 and inputs[0].is_dir()) else records[0][2].parent
    out_png = out_png or (base_dir / "dashboard.png")
    out_json = out_json or (base_dir / "report.json")

    analyzed = []
    with tempfile.TemporaryDirectory() as tmp:
        cli_bin = compile_align_cli(Path(tmp))
        for label, meta, raw_path in records:
            words, z, gains, clipped = decode_raw_words(raw_path)
            cmd = meta.get("command", {})
            fs_hz = float(cmd.get("rate_msps", 40.0)) * 1e6
            pilot_hz = cmd.get("pilot_offset_hz")
            pilot_rf_hz = cmd.get("pilot_rf_hz")
            gain_changes = int(np.count_nonzero(gains != gains[0]))
            dc_i = float(np.mean(np.real(z)))
            dc_q = float(np.mean(np.imag(z)))
            rms = float(np.sqrt(np.mean(np.abs(z - np.mean(z)) ** 2)))
            peak = float(np.max(np.abs(z)))
            freqs_mhz, mag_db = spectrum_dbfs(z, fs_hz)
            pk_pos, pk_neg, irr_db = image_rejection_db(freqs_mhz, mag_db, pilot_hz)

            est = run_c_estimator(cli_bin, raw_path, fs_hz, pilot_hz, pilot_rf_hz)
            if est is None and "header" in meta and "clock_scale_ppm" in meta["header"]:
                h = meta["header"]
                est = {
                    "ok": True,
                    "phase_rad": h["phase_rad"],
                    "freq_offset_hz": h["freq_offset_hz"],
                    "phase_rms_rad": h["phase_rms_rad"],
                    "freq_stderr_hz": h["freq_stderr_hz"],
                    "snr_db": h["snr_db"],
                    "clock_scale_ppm": h["clock_scale_ppm"],
                }

            t_us, ph = (None, None)
            if pilot_hz:
                t_us, ph = block_phase_series(z, fs_hz, float(pilot_hz))

            analyzed.append({
                "label": label,
                "port": meta.get("port", ""),
                "source": meta.get("source", "hardware"),
                "samples": int(len(z)),
                "rate_msps": fs_hz / 1e6,
                "pilot_hz": pilot_hz,
                "pilot_rf_hz": pilot_rf_hz,
                "dc_i_counts": round(dc_i, 3),
                "dc_q_counts": round(dc_q, 3),
                "rms_counts": round(rms, 3),
                "peak_counts": round(peak, 2),
                "clipped_samples": clipped,
                "gain_index": int(gains[0]) if meta.get("wire",{}).get("wire_bits",32)==32 else None,
                "gain_changes": gain_changes,
                "pilot_dbfs": None if pk_pos is None else round(pk_pos, 2),
                "image_dbfs": None if pk_neg is None else round(pk_neg, 2),
                "irr_db": None if irr_db is None else round(irr_db, 2),
                "estimator": est,
                "raw_sha256": meta.get("raw_sha256"),
                "demo_truth": meta.get("demo_truth"),
                "local_start_us": meta.get("header", {}).get("capture_start_local_us"),
                "_z": z, "_fs": fs_hz, "_f": freqs_mhz, "_mag": mag_db, "_t": t_us, "_ph": ph,
            })

    # Pairwise cross-checks (clock ppm & triangle closure)
    pairwise = []
    closure_ppm = None
    valid_est = [a for a in analyzed if a["estimator"] and a["estimator"].get("ok")]
    for idx in range(len(valid_est)):
        for jdx in range(idx + 1, len(valid_est)):
            a, b = valid_est[idx], valid_est[jdx]
            dppm = a["estimator"]["clock_scale_ppm"] - b["estimator"]["clock_scale_ppm"]
            df_hz = a["estimator"]["freq_offset_hz"] - b["estimator"]["freq_offset_hz"]
            pairwise.append({
                "pair": f"{a['label']} - {b['label']}",
                "delta_clock_ppm": round(float(dppm), 6),
                "delta_freq_hz": round(float(df_hz), 3),
            })
    if len(valid_est) >= 3:
        p0, p1, p2 = (x["estimator"]["clock_scale_ppm"] for x in valid_est[:3])
        closure_ppm = float((p0 - p1) + (p1 - p2) + (p2 - p0))

    # --- Render Dashboard ---
    n_cols = len(analyzed)
    fig, axes = plt.subplots(3, n_cols, figsize=(max(6.2, 5.2 * n_cols), 9.6), squeeze=False, constrained_layout=True)

    for col, a in enumerate(analyzed):
        z = a["_z"]
        fs = a["_fs"]
        t_ns = np.arange(min(len(z), max(128, int(fs * 4e-6)))) / fs * 1e6

        # Row 0: Time-domain I/Q (first ~4 us)
        ax0 = axes[0, col]
        ax0.plot(t_ns, np.real(z[:len(t_ns)]), lw=0.95, label="I")
        ax0.plot(t_ns, np.imag(z[:len(t_ns)]), lw=0.95, label="Q", alpha=0.85)
        ax0.axhline(511, color="r", ls=":", lw=0.7, alpha=0.6)
        ax0.axhline(-512, color="r", ls=":", lw=0.7, alpha=0.6)
        clip_tag = "CLIP!" if a["clipped_samples"] else "ok"
        ax0.set_title(
            f"{a['label']} ({a['rate_msps']:.0f} MS/s, g={a['gain_index']}, {clip_tag})\n"
            f"DC=({a['dc_i_counts']:+.1f}, {a['dc_q_counts']:+.1f})  RMS={a['rms_counts']:.1f}",
            fontsize=9.5,
        )
        ax0.set_xlabel("time (µs)", fontsize=8)
        ax0.set_ylabel("counts (10-bit)", fontsize=8)
        ax0.set_ylim(-560, 560)
        ax0.legend(fontsize=7.5, loc="upper right")
        ax0.tick_params(labelsize=7.5)

        # Row 1: Hann-windowed FFT spectrum
        ax1 = axes[1, col]
        ax1.plot(a["_f"], a["_mag"], lw=0.75, color="#1f4e79")
        if a["pilot_hz"]:
            fp = a["pilot_hz"] / 1e6
            ax1.axvline(fp, color="#2ca02c", ls="--", lw=0.9, label=f"+pilot {fp:.2f} MHz")
            ax1.axvline(-fp, color="#d62728", ls=":", lw=0.9, label=f"image {-fp:.2f} MHz")
        irr_str = f"IRR={a['irr_db']:.1f} dB" if a["irr_db"] is not None else "no pilot"
        ax1.set_title(f"Spectrum (dBFS) · {irr_str}", fontsize=9.5)
        ax1.set_xlabel("baseband freq (MHz)", fontsize=8)
        ax1.set_ylabel("dBFS", fontsize=8)
        ax1.set_ylim(-95, 5)
        ax1.grid(alpha=0.25)
        if a["pilot_hz"]:
            ax1.legend(fontsize=7, loc="lower right")
        ax1.tick_params(labelsize=7.5)

        # Row 2: Unwrapped phase slope & linear fit (or IQ constellation if no pilot)
        ax2 = axes[2, col]
        if a["_t"] is not None and a["estimator"] and a["estimator"].get("ok"):
            est = a["estimator"]
            t_us = a["_t"]
            ph = a["_ph"]
            ph_fit = ph[0] + 2.0 * math.pi * est["freq_offset_hz"] * (t_us - t_us[0]) * 1e-6
            # Re-center fit to match wrapped mean offset visually
            ph_fit += np.mean(ph - ph_fit)
            ax2.plot(t_us, np.rad2deg(ph - ph[0]), ".", ms=3.5, label="block phase")
            ax2.plot(t_us, np.rad2deg(ph_fit - ph[0]), "-", lw=1.3, label="linear fit")
            rms_deg = math.degrees(est["phase_rms_rad"])
            ps = (est["phase_rms_rad"] / (2.0 * math.pi * a["pilot_rf_hz"]) * 1e12) if a["pilot_rf_hz"] else 0.0
            ax2.set_title(
                f"Δf={est['freq_offset_hz']:+.1f} Hz ({est['clock_scale_ppm']:+.3f} ppm)\n"
                f"RMS={rms_deg:.2f}° ({ps:.2f} ps)  SNR={est['snr_db']:.1f} dB",
                fontsize=9.2,
            )
            ax2.set_xlabel("time (µs)", fontsize=8)
            ax2.set_ylabel("unwrapped phase (deg)", fontsize=8)
            ax2.grid(alpha=0.25)
            ax2.legend(fontsize=7.2, loc="best")
        else:
            step = max(1, len(z) // 2000)
            ax2.scatter(np.real(z[::step]), np.imag(z[::step]), s=2, alpha=0.4)
            ax2.set_title("I/Q Constellation (no pilot fit)", fontsize=9.5)
            ax2.set_xlabel("I (counts)", fontsize=8)
            ax2.set_ylabel("Q (counts)", fontsize=8)
            ax2.set_xlim(-550, 550)
            ax2.set_ylim(-550, 550)
            ax2.set_aspect("equal", "box")
        ax2.tick_params(labelsize=7.5)

    pair_note = ""
    if pairwise:
        parts = [f"{p['pair']}: {p['delta_clock_ppm']:+.4f} ppm" for p in pairwise]
        pair_note = "  |  " + "  ·  ".join(parts)
        if closure_ppm is not None:
            pair_note += f"  (closure {closure_ppm:.2e} ppm)"
    src_note = "SIMULATED DEMO DATA" if any(a["source"] == "demo_synthetic" for a in analyzed) else "USB HARDWARE CAPTURES"
    fig.suptitle(
        f"SAWAIZ ESP32-C3 Raw I/Q Dashboard · {src_note} ({len(analyzed)} board{'s' if len(analyzed)!=1 else ''})"
        + (f"\n{pair_note[5:]}" if pair_note else ""),
        fontsize=10.5, fontweight="bold",
    )
    fig.savefig(out_png, dpi=150)
    plt.close(fig)

    # Strip private numpy arrays before JSON dump
    clean = [{k: v for k, v in a.items() if not k.startswith("_")} for a in analyzed]
    report = {
        "source": src_note,
        "captures": clean,
        "pairwise": pairwise,
        "triangle_closure_ppm": closure_ppm,
        "triangle_closure_note": "algebraic identity of the three clock estimates; not an independent check",
        "dashboard_png": out_png.name,
    }
    txrx_path = base_dir / "txrx_observer.json"
    txrx = json.loads(txrx_path.read_text()) if txrx_path.exists() else None
    if txrx is not None:
        report["txrx"] = {k: v for k, v in txrx.items() if k != "words"}
    out_json.write_text(json.dumps(report, indent=2) + "\n")
    if export_viewers:
        from validate_c3_session import write_acceptance
        from export_viewers import export_session
        acceptance = write_acceptance(base_dir, report, txrx)
        report["acceptance_pass"] = acceptance["pass"]
        export_session(base_dir, analyzed, report, acceptance, txrx)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("inputs", nargs="+", type=Path, help="session dir, .json, or .raw files")
    p.add_argument("--out", type=Path, default=None, help="output dashboard PNG path")
    p.add_argument("--report", type=Path, default=None, help="output JSON report path")
    p.add_argument("--viewers", action="store_true",
                   help="write acceptance.json and refresh the desktop and Vision Pro apps")
    args = p.parse_args()
    report = render(args.inputs, args.out, args.report, export_viewers=args.viewers)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
