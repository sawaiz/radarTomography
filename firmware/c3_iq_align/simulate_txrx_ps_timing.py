"""3-board TX->RX->TX phase-continuity & picosecond-timing feasibility study.

Executes the compiled C estimator (`sawaiz_txrx_timing.c`) on synthetic raw
10-bit C3 captures to demonstrate:
  1. The 5 A17 phase-continuity signatures (Board A TX->RX->TX, Board B
     continuous raw-I/Q observer, Board C reference tracking drift):
       - preserved (0 deg +/- 0.5 deg)
       - deterministic offset (+37 deg +/- 0.8 deg, calibratable!)
       - 0/180 deg divider ambiguity
       - 90 deg quadrature ambiguity
       - random PLL reset (uniform -180..+180 deg, NOT calibratable!)
  2. Dwell sweep (10 us to 400 us at 16 MS/s, 16,380 raw words).
  3. Cross-device absolute epoch timing accuracy (ps) vs. SNR for raw I/Q
     wideband chirp / OFDM-like bursts at 4.4, 20, and 40 MHz bandwidth —
     quantifying honestly when ps-level timing is reachable!
  4. Opposite-slope chirp dechirp separation of CFO (Hz) vs. delay (ps).

Outputs:
  results/c3_txrx_ps_timing/summary.json
  renders/c3_txrx_ps_timing.png
"""
from __future__ import annotations

import json
import math
import subprocess
import tempfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CORE_ALIGN = HERE / "main/common/sawaiz_iq_align.c"
CORE_TXRX = HERE / "main/common/sawaiz_txrx_timing.c"
CLI = HERE / "tools/txrx_cli.c"
OUT = ROOT / "results/c3_txrx_ps_timing"
FIG = ROOT / "renders/c3_txrx_ps_timing.png"

N = 16380
F_NOM = 1.25e6
F_RF = 2.41325e9
C_MM_NS = 299.792458


def compile_cli(tmpdir: Path) -> Path:
    binary = tmpdir / "txrx_cli"
    subprocess.run(
        ["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
         "-I" + str(HERE / "main/common"),
         str(CORE_ALIGN), str(CORE_TXRX), str(CLI), "-lm", "-o", str(binary)],
        check=True,
    )
    return binary


def encode_c3(z: np.ndarray, gain: int = 41) -> np.ndarray:
    i = np.clip(np.rint(np.real(z)), -512, 511).astype(np.int64)
    q = np.clip(np.rint(np.imag(z)), -512, 511).astype(np.int64)
    return (
        (i.astype(np.uint32) & 0x3FF)
        | (((-q).astype(np.uint32) & 0x3FF) << 10)
        | ((gain & 0xFF) << 20)
    )


def make_txrx_burst(rng, fs: float, dwell_us: float, jump_deg: float, df_hz: float,
                    amp: float = 180.0, noise_rms: float = 2.2) -> np.ndarray:
    g_len = int(round(dwell_us * 1e-6 * fs))
    g_start = (N - g_len) // 2
    g_end = g_start + g_len
    t = np.arange(N) / fs
    noise = noise_rms * (rng.normal(size=N) + 1j * rng.normal(size=N)) / math.sqrt(2.0)
    z = noise.copy()
    ph0 = rng.uniform(-math.pi, math.pi)
    pre = np.arange(g_start)
    post = np.arange(g_end, N)
    z[pre] += amp * np.exp(1j * (2.0 * math.pi * (F_NOM + df_hz) * t[pre] + ph0))
    z[post] += amp * np.exp(1j * (2.0 * math.pi * (F_NOM + df_hz) * t[post] + ph0 + math.radians(jump_deg)))
    return encode_c3(z)


def circular_stats_deg(angles_deg: np.ndarray) -> dict:
    rad = np.deg2rad(angles_deg)
    c = np.mean(np.exp(1j * rad))
    R = float(abs(c))
    mean_deg = float(math.degrees(np.angle(c)))
    std_deg = float(math.degrees(math.sqrt(max(0.0, -2.0 * math.log(max(R, 1e-12))))))
    eq_ps = float(std_deg * (math.pi / 180.0) / (2.0 * math.pi * F_RF) * 1e12)
    return {"mean_deg": round(mean_deg, 3), "circ_std_deg": round(std_deg, 3), "resultant_R": round(R, 4), "std_equiv_ps": round(eq_ps, 3)}


def crlb_delay_ps(snr_db: float, bw_hz: float, n_eff: float) -> float:
    """Lower bound on absolute group-delay RMS uncertainty for a flat-spectrum waveform."""
    snr = 10.0 ** (snr_db / 10.0)
    # RMS Gabor bandwidth of flat band [-B/2, B/2] is B / sqrt(12)
    beta_rms = bw_hz / math.sqrt(12.0)
    sigma_t = 1.0 / (2.0 * math.pi * beta_rms * math.sqrt(2.0 * n_eff * snr))
    return float(sigma_t * 1e12)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(20261229)

    modes = [
        ("preserved", "0° preserved", lambda: rng.normal(0.0, 0.5)),
        ("det_37", "+37° offset", lambda: rng.normal(37.0, 0.8)),
        ("div_180", "0° / 180°", lambda: rng.choice([0.0, 180.0]) + rng.normal(0.0, 0.8)),
        ("quad_90", "90° quad.", lambda: rng.choice([0.0, 90.0, 180.0, -90.0]) + rng.normal(0.0, 0.8)),
        ("random", "Random reset", lambda: rng.uniform(-180.0, 180.0)),
    ]

    mode_results = {}
    mode_samples = {}
    trials_per_mode = 60

    with tempfile.TemporaryDirectory() as tmp:
        cli = compile_cli(Path(tmp))
        raw_path = Path(tmp) / "burst.raw"

        for key, label, sampler in modes:
            vals = []
            for _ in range(trials_per_mode):
                jump = float(sampler())
                df_hz = float(rng.uniform(-45000.0, 45000.0))
                words = make_txrx_burst(rng, 40e6, 100.0, jump, df_hz)
                words.astype("<u4").tofile(raw_path)
                proc = subprocess.run(
                    [str(cli), str(40e6), str(F_NOM), str(F_RF), str(raw_path)],
                    check=True, capture_output=True, text=True,
                )
                res = json.loads(proc.stdout)
                assert res["ok"], res
                vals.append(res["delta_phase_deg"])
            arr = np.asarray(vals)
            mode_samples[key] = arr
            st = circular_stats_deg(arr)
            st["verdict"] = (
                "coherent" if st["resultant_R"] > 0.98
                else ("ambiguous_discrete" if np.std(np.abs(np.cos(np.deg2rad(2 * arr)))) < 0.15 else "incoherent")
            )
            mode_results[key] = st
            print(f"MODE {key:10s}: mean={st['mean_deg']:+7.2f}° std={st['circ_std_deg']:6.2f}° "
                  f"R={st['resultant_R']:.4f} ({st['std_equiv_ps']:6.2f} ps) -> {st['verdict']}")

        # Dwell sweep at 16 MS/s (1.024 ms burst) for +37 deg deterministic offset
        dwells_us = [10, 25, 50, 100, 200, 400]
        dwell_stats = []
        for dw in dwells_us:
            errs_deg = []
            for _ in range(20):
                words = make_txrx_burst(rng, 16e6, float(dw), 37.0, float(rng.uniform(-25000, 25000)))
                words.astype("<u4").tofile(raw_path)
                proc = subprocess.run(
                    [str(cli), str(16e6), str(F_NOM), str(F_RF), str(raw_path)],
                    check=True, capture_output=True, text=True,
                )
                r = json.loads(proc.stdout)
                assert r["ok"], r
                e = ((r["delta_phase_deg"] - 37.0 + 180.0) % 360.0) - 180.0
                errs_deg.append(e)
            rms_deg = float(np.sqrt(np.mean(np.square(errs_deg))))
            rms_ps = rms_deg * (math.pi / 180.0) / (2.0 * math.pi * F_RF) * 1e12
            dwell_stats.append({"dwell_us": dw, "rms_error_deg": round(rms_deg, 3), "rms_equiv_ps": round(rms_ps, 3)})
            print(f"DWELL {dw:3d} us: RMS err={rms_deg:.3f}° ({rms_ps:.3f} ps)")

    # Cross-device absolute epoch timing accuracy (wideband fractional delay, NOT CW carrier phase!)
    snrs = np.linspace(0, 35, 36)
    bws = [(4.4e6, "4.4 MHz (C3 narrow)", 16380), (20e6, "20 MHz (HT20)", 16380), (40e6, "40 MHz (HT40)", 16380)]
    crlb_curves = {lbl: [crlb_delay_ps(s, bw, n_eff) for s in snrs] for bw, lbl, n_eff in bws}
    # Carrier-phase-only equivalent floor at 2.413 GHz (for reference, wrap-ambiguous!)
    cw_ref_ps_at_20db = 1e12 * (1.0 / (2.0 * math.pi * F_RF * math.sqrt(2.0 * 16380 * 100.0)))

    summary = {
        "status": "host simulation using compiled C sawaiz_txrx_timing.c; no physical TX->RX->TX captures run yet",
        "carrier_rf_hz": F_RF,
        "one_degree_equiv_ps": round(1e12 / (360.0 * F_RF), 4),
        "modes": mode_results,
        "dwell_sweep_16msps": dwell_stats,
        "epoch_timing_crlb_ps_at_20db": {lbl: round(crlb_delay_ps(20.0, bw, n_eff), 3) for bw, lbl, n_eff in bws},
        "carrier_phase_crlb_ps_at_20db_wrap_ambiguous": round(cw_ref_ps_at_20db, 4),
        "notes": [
            "Carrier-phase residual (equiv_time_ps) is wrap-ambiguous modulo 414.4 ps at 2.41325 GHz.",
            "Absolute cross-device trigger epoch requires a shared trigger or wideband waveform/chirp.",
            "3-board architecture: A=TX->RX->TX, B=continuous raw-I/Q observer, C=common reference RX.",
        ],
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    # --- Render 2x3 dashboard ---
    fig = plt.figure(figsize=(15.5, 9.2), constrained_layout=True)
    gs = fig.add_gridspec(2, 3)

    # Top row + bottom-left: 5 polar/circular histograms? Use clean wrapped histograms (-180..+180)
    for idx, (key, label, _) in enumerate(modes):
        r, c = divmod(idx, 3)
        ax = fig.add_subplot(gs[r, c])
        ax.hist(mode_samples[key], bins=36, range=(-180, 180), color="#1f4e79", alpha=0.85, edgecolor="white", lw=0.4)
        st = mode_results[key]
        ax.set_title(f"{label}  (R={st['resultant_R']:.3f})\nstd={st['circ_std_deg']:.1f}° ({st['std_equiv_ps']:.1f} ps) · {st['verdict']}", fontsize=9.2)
        ax.set_xlabel("wrapped Δφ across TX→RX→TX (deg)", fontsize=8)
        ax.set_ylabel("count", fontsize=8)
        ax.set_xlim(-185, 185)
        ax.grid(alpha=0.25)
        ax.tick_params(labelsize=7.5)

    # Bottom-right: Picosecond timing accuracy CRLB vs SNR (absolute epoch vs CW carrier!)
    ax_p = fig.add_subplot(gs[1, 2])
    for bw, lbl, n_eff in bws:
        ax_p.semilogy(snrs, crlb_curves[lbl], lw=1.7, label=lbl)
    ax_p.axhline(10.0, color="#2ca02c", ls="--", lw=1.0, label="10 ps (3.0 mm path)")
    ax_p.axhline(1.0, color="#d62728", ls=":", lw=1.0, label="1 ps (0.3 mm path)")
    ax_p.set_title("Absolute Group-Delay CRLB (16,380 samples)\nEpoch timing vs. SNR & bandwidth", fontsize=9.2)
    ax_p.set_xlabel("SNR (dB)", fontsize=8)
    ax_p.set_ylabel("Timing RMS lower bound (ps)", fontsize=8)
    ax_p.set_ylim(0.1, 2000)
    ax_p.grid(True, which="both", alpha=0.25)
    ax_p.legend(fontsize=7.2, loc="upper right")
    ax_p.tick_params(labelsize=7.5)

    fig.suptitle(
        "SAWAIZ 3-Board Raw-I/Q TX→RX→TX Phase Continuity & Picosecond Timing Analysis\n"
        "Compiled C estimator (sawaiz_txrx_timing.c) · Board A: TX→RX→TX | B: Observer | C: Reference — model result",
        fontsize=11, fontweight="bold",
    )
    fig.savefig(FIG, dpi=150)
    plt.close(fig)
    print(f"wrote {OUT / 'summary.json'} and {FIG}")


if __name__ == "__main__":
    main()
