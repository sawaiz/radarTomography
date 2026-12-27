"""Render the raw OpenEMS port-data validation figures for README and A16.

Reads the processed openEMS curves and the recorded parallel-RLC fits, then
writes two high-resolution figures:

* renders/openems_ring_validation.png
* renders/openems_patch_mesh.png

The data are raw openEMS lumped-port extractions from Chimera.  The dashed
fits are post-processing models; they are not extra solver results.  Run from
the repository root:

  .venv/bin/python openems_validation_figures.py
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = Path("renders")
DATA = Path("results/sawaiz_ideal_design/openems_curves.npz")
META = Path("results/sawaiz_ideal_design/openems_validation.json")
AMBER = "#ffdf9e"
INK = "#17354b"
BLUE = "#2d72b8"
TEAL = "#00786e"
ORANGE = "#e66b1a"
GREY = "#8c989c"


def db(x):
    return 20 * np.log10(np.maximum(np.abs(x), 1e-15))


def fit_z(freq_ghz, fit):
    """Linearized parallel-RLC fit used when the recorded Q was extracted."""
    x = 2 * fit["Q"] * (freq_ghz - fit["f0"]) / fit["f0"]
    return fit["R"] / (1 + 1j * x)


def panel_label(ax, letter, title):
    ax.set_title(f"({letter}) {title}", loc="left", fontsize=11.5, color=INK)


def setup(ax):
    ax.grid(alpha=.16, lw=.6, color="#aab4b8")
    ax.tick_params(labelsize=9)
    for spine in ax.spines.values():
        spine.set_color("#9fa9ad")


def load():
    data = np.load(DATA)
    meta = json.loads(META.read_text())
    return data, meta


def ring_figure(data, meta):
    ring = meta["ring_validation"]
    cal = meta["calibration_run"]
    f08 = data["ring_t08_gap5_f_Hz"] / 1e9
    f16 = data["ring_t16_gap5_f_Hz"] / 1e9
    s08 = data["ring_t08_gap5_S11"]
    s16 = data["ring_t16_gap5_S11"]
    z08 = data["ring_t08_gap5_Z"]
    z16 = data["ring_t16_gap5_Z"]
    x21 = db(data["ring_t08_gap5_S21_CROSS"])
    fit08 = {"R": ring["R_resonance_ohm"], "Q": ring["Q_fit"],
             "f0": ring["parallel_resonance_GHz"]}
    fit16 = {"R": cal["R_resonance_ohm"], "Q": cal["Q_fit"],
             "f0": cal["parallel_resonance_GHz"]}

    fig, ax = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle("OpenEMS ring validation — 42/22 mm hexagonal ring, 50 Ω H probe",
                 fontsize=16, fontweight="bold", color=INK, y=.978)

    # (a) raw S11
    ax0 = ax[0, 0]
    ax0.axvspan(2.4, 2.48, color=AMBER, alpha=.55, lw=0)
    ax0.plot(f08, db(s08), color=BLUE, lw=1.8, label="0.8 mm carrier, 5 mm air (selected)")
    ax0.plot(f16, db(s16), color=ORANGE, lw=1.8, label="1.6 mm carrier, 5 mm air (calibration)")
    ax0.axvline(fit08["f0"], color=BLUE, ls="--", lw=1.0)
    ax0.axvline(fit16["f0"], color=ORANGE, ls="--", lw=1.0)
    ax0.text(fit08["f0"] + .006, -17.5, "2.461", color=BLUE, fontsize=8.5)
    ax0.text(fit16["f0"] - .006, -17.5, "2.309", color=ORANGE, fontsize=8.5, ha="right")
    ax0.set(xlim=(2.15, 2.75), ylim=(-19, 0.5),
            xlabel="Frequency (GHz)", ylabel="Raw H-port S11 (dB)")
    panel_label(ax0, "a", "H-port S11, unmatched probe")
    ax0.legend(loc="upper left", fontsize=8, framealpha=.92)
    setup(ax0)

    # (b) input resistance and post-processing fit
    ax1 = ax[0, 1]
    ax1.axvspan(2.4, 2.48, color=AMBER, alpha=.55, lw=0)
    for f, z, fit, color, label in [
        (f08, z08, fit08, BLUE, "0.8 mm carrier"),
        (f16, z16, fit16, ORANGE, "1.6 mm carrier"),
    ]:
        sel = (f >= 2.27) & (f <= 2.55)
        ax1.plot(f[sel], z[sel].real, color=color, lw=1.4, alpha=.8, label=label + " raw")
        ff = np.linspace(fit["f0"] - .055, fit["f0"] + .055, 301)
        ax1.plot(ff, fit_z(ff, fit).real, color=color, lw=1.6, ls="--",
                 label=label + " fit")
        ax1.axvline(fit["f0"], color=color, lw=.9, ls=":")
    ax1.set(xlim=(2.25, 2.57), ylim=(0, 940), xlabel="Frequency (GHz)",
            ylabel="Input resistance (Ω)")
    panel_label(ax1, "b", "High-Z parallel pole (post-processing fit)")
    ax1.legend(fontsize=7.2, loc="upper left", ncol=2, framealpha=.92)
    ax1.text(fit08["f0"] + .008, fit08["R"] * .88,
             f"2.461 GHz\nQ≈{fit08['Q']:.1f}\nR≈{fit08['R']:.0f} Ω",
             fontsize=8.3, color=BLUE)
    setup(ax1)

    # (c) input reactance
    ax2 = ax[1, 0]
    ax2.axvspan(2.4, 2.48, color=AMBER, alpha=.55, lw=0)
    ax2.axhline(0, color=GREY, lw=.9)
    for f, z, fit, color in [(f08, z08, fit08, BLUE), (f16, z16, fit16, ORANGE)]:
        sel = (f >= 2.27) & (f <= 2.55)
        ax2.plot(f[sel], z[sel].imag, color=color, lw=1.4, alpha=.8)
        ff = np.linspace(fit["f0"] - .055, fit["f0"] + .055, 301)
        ax2.plot(ff, fit_z(ff, fit).imag, color=color, lw=1.6, ls="--")
        ax2.axvline(fit["f0"], color=color, lw=.9, ls=":")
    ax2.set(xlim=(2.25, 2.57), ylim=(-430, 550), xlabel="Frequency (GHz)",
            ylabel="Input reactance (Ω)")
    panel_label(ax2, "c", "Reactance crosses zero at each parallel pole")
    setup(ax2)

    # (d) H-to-V probe coupling
    ax3 = ax[1, 1]
    ax3.axvspan(2.4, 2.48, color=AMBER, alpha=.55, lw=0)
    ax3.plot(f08, x21, color=TEAL, lw=1.6)
    i = int(np.argmin(abs(f08 - 2.44)))
    ax3.plot([f08[i]], [x21[i]], "o", color=TEAL, ms=5)
    ax3.annotate(f"{x21[i]:.1f} dB at 2.440 GHz", (f08[i], x21[i]),
                 xytext=(2.20, -29), fontsize=9, color=TEAL,
                 arrowprops=dict(arrowstyle="->", color=TEAL, lw=.8))
    ax3.set(xlim=(2.15, 2.75), ylim=(-85, 0),
            xlabel="Frequency (GHz)", ylabel="H-to-V port coupling (dB)")
    panel_label(ax3, "d", "Raw H→V coupling, V probe at (0,18.5)")
    ax3.text(2.305, -78, "Selected V feed is (0,16);\nthe symmetric case has not been run separately.",
             fontsize=8, color=INK)
    setup(ax3)

    fig.text(.5, .010,
             "Raw openEMS FDTD, v0.0.36-93-g7b9cd51: PEC ground, FR4 εr 4.3 / tanδ 0.018, 1 mm in-plane mesh, "
             "50 Ω lumped port. Ring carrier only: no 5 GHz patch, coils, switches, matching, housing or feed transition.\n"
             "Dashed lines are a parallel-RLC fit to the extracted input impedance; high-Z poles, not raw S11 minima, identify the n=1 mode.",
             ha="center", fontsize=8, color=INK)
    fig.tight_layout(rect=(0, .055, 1, .95))
    path = OUT / "openems_ring_validation.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=190, bbox_inches="tight")
    plt.close(fig)
    return path


def patch_figure(data, meta):
    p = meta["patch_validation"]["meshes"]
    f1 = data["patch13_mesh1_f_Hz"] / 1e9
    f05 = data["patch13_mesh05_f_Hz"] / 1e9
    s1 = data["patch13_mesh1_S11"]
    s05 = data["patch13_mesh05_S11"]
    z1 = data["patch13_mesh1_Z"]
    z05 = data["patch13_mesh05_Z"]
    fit1 = {"R": p["1.0mm"]["R_resonance_ohm"], "Q": p["1.0mm"]["Q_fit"],
            "f0": p["1.0mm"]["parallel_resonance_GHz"]}
    fit05 = {"R": p["0.5mm"]["R_resonance_ohm"], "Q": p["0.5mm"]["Q_fit"],
             "f0": p["0.5mm"]["parallel_resonance_GHz"]}

    fig, ax = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle("OpenEMS 13 mm 5.8 GHz patch — mesh sensitivity and probe loading",
                 fontsize=16, fontweight="bold", color=INK, y=.978)

    ax0 = ax[0, 0]
    ax0.axvspan(5.725, 5.875, color=AMBER, alpha=.55, lw=0)
    ax0.plot(f1, db(s1), color=ORANGE, lw=1.5, label="1.0 mm in-plane mesh")
    ax0.plot(f05, db(s05), color=BLUE, lw=1.7, label="0.5 mm in-plane mesh")
    ax0.axvline(fit1["f0"], color=ORANGE, ls="--", lw=1.0)
    ax0.axvline(fit05["f0"], color=BLUE, ls="--", lw=1.0)
    ax0.axvline(5.8, color=GREY, ls=":", lw=1.0)
    ax0.text(fit05["f0"] + .025, -11.2, "5.514", color=BLUE, fontsize=8.5)
    ax0.text(fit1["f0"] - .025, -11.2, "5.137", color=ORANGE, fontsize=8.5, ha="right")
    ax0.text(5.802, -1.0, "5.8 target", color=GREY, fontsize=8, rotation=90, va="top")
    ax0.set(xlim=(5.0, 6.2), ylim=(-12, 0.5), xlabel="Frequency (GHz)",
            ylabel="Raw H-port S11 (dB)")
    panel_label(ax0, "a", "Raw S11, no ring, 50 Ω probe")
    ax0.legend(loc="upper left", fontsize=8, framealpha=.92)
    setup(ax0)

    ax1 = ax[0, 1]
    for f, z, fit, color in [(f1, z1, fit1, ORANGE), (f05, z05, fit05, BLUE)]:
        sel = (f >= 4.9) & (f <= 5.9)
        ax1.plot(f[sel], z[sel].real, color=color, lw=1.3, alpha=.75)
        ff = np.linspace(fit["f0"] - .18, fit["f0"] + .18, 301)
        ax1.plot(ff, fit_z(ff, fit).real, color=color, ls="--", lw=1.6)
        ax1.axvline(fit["f0"], color=color, ls=":", lw=.9)
    ax1.set(xlim=(4.95, 5.95), ylim=(0, 165), xlabel="Frequency (GHz)",
            ylabel="Input resistance (Ω)")
    panel_label(ax1, "b", "Input resistance and parallel pole")
    ax1.text(5.535, 145, "0.5 mm: 5.514 GHz\nQ≈27.6, R≈140 Ω", color=BLUE, fontsize=8.3)
    ax1.text(4.98, 25, "1.0 mm: 5.137 GHz\nQ≈35.2, R≈131 Ω", color=ORANGE, fontsize=8.3)
    setup(ax1)

    ax2 = ax[1, 0]
    for f, z, fit, color, label in [(f1, z1, fit1, ORANGE, "1.0 mm"),
                                     (f05, z05, fit05, BLUE, "0.5 mm")]:
        sel = (f >= 4.9) & (f <= 5.9)
        ax2.plot(f[sel], z[sel].imag, color=color, lw=1.3, alpha=.75, label=label + " raw")
        ff = np.linspace(fit["f0"] - .18, fit["f0"] + .18, 301)
        ax2.plot(ff, fit_z(ff, fit).imag, color=color, ls="--", lw=1.5,
                 label=label + " fit")
        ax2.axvline(fit["f0"], color=color, ls=":", lw=.9)
    ax2.axhline(0, color=GREY, lw=.9)
    ax2.set(xlim=(4.95, 5.95), ylim=(-330, 380), xlabel="Frequency (GHz)",
            ylabel="Input reactance (Ω)")
    panel_label(ax2, "c", "Input reactance and parallel pole")
    ax2.legend(fontsize=7.5, loc="lower right", ncol=2, framealpha=.92)
    setup(ax2)

    ax3 = ax[1, 1]
    labels = ["1.0 mm\nmesh", "0.5 mm\nmesh"]
    vals = [fit1["f0"], fit05["f0"]]
    ax3.axhspan(5.725, 5.875, color=AMBER, alpha=.5, lw=0)
    bars = ax3.bar([0, 1], vals, width=.55, color=[ORANGE, BLUE], alpha=.9)
    ax3.axhline(5.7877, color=INK, ls="--", lw=1.2)
    ax3.text(1.50, 5.7905, "scalar 5.788 GHz\n(13 mm sizing)", color=INK,
             fontsize=8.5, ha="right")
    for bar, v in zip(bars, vals):
        ax3.text(bar.get_x() + bar.get_width() / 2, v - .12, f"{v:.3f}\nGHz",
                 ha="center", va="center", color="white", fontsize=10, fontweight="bold")
    ax3.set_xticks([0, 1], labels)
    ax3.set(xlim=(-.55, 1.55), ylim=(4.95, 5.95),
            ylabel="Apparent parallel-pole frequency (GHz)")
    panel_label(ax3, "d", "Mesh sensitivity — not yet converged")
    ax3.grid(axis="y", alpha=.16, lw=.6, color="#aab4b8")
    ax3.tick_params(labelsize=9)
    ax3.set_xlabel("In-plane mesh")

    fig.text(.5, .010,
             "Raw openEMS FDTD, v0.0.36-93-g7b9cd51: 13 mm hex PEC patch, full PEC ground, 1.2906 mm FR4 εr 4.3 / tanδ 0.018, "
             "50 Ω lumped probe at (3,0). No 2.4 GHz ring, coils, switches, matching, housing or feed transition.\n"
             "Both runs are under-resolved and probe-loaded; S11 minima are not used as resonance. Coarse/fine meshes use the same port and geometry.",
             ha="center", fontsize=8, color=INK)
    fig.subplots_adjust(left=.075, right=.985, top=.90, bottom=.105, hspace=.30, wspace=.20)
    path = OUT / "openems_patch_mesh.png"
    fig.savefig(path, dpi=190)
    plt.close(fig)
    return path


def main():
    data, meta = load()
    ring = ring_figure(data, meta)
    patch = patch_figure(data, meta)
    print(ring)
    print(patch)


if __name__ == "__main__":
    main()
