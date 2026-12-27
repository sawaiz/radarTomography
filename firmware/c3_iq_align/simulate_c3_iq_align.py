"""Host simulation of the C3 IQ pilot estimator and clock/phase alignment.

The C estimator is compiled and executed for every synthetic capture; this
script does not reimplement its phase fit. The RF/clock model is intentionally
simple: an external CW pilot and a common complex test waveform arrive at two
independently clocked C3 receivers. Both captures start at the same true time
for the waveform-alignment check. Absolute capture epoch is NOT solved by a
single CW pilot.
"""
import json
import math
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from scipy.interpolate import CubicSpline


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CORE = HERE / "main/common/sawaiz_iq_align.c"
CLI = HERE / "tools/align_cli.c"
OUT = ROOT / "results/c3_iq_align"
FIGURE = ROOT / "renders/c3_iq_align_simulation.png"
N = 16380
LO_NOM_HZ = 2.412e9
PILOT_OFFSET_HZ = 1.25e6
PILOT_RF_HZ = LO_NOM_HZ + PILOT_OFFSET_HZ
PILOT_COUNTS = 115.0
DATA_RMS_COUNTS = 18.0
NOISE_COUNTS = 2.2
GAIN = 31
RATE_CODES = {80e6: 0, 40e6: 1, 16e6: 6}


def compile_cli(directory):
    binary = Path(directory) / "align_cli"
    subprocess.run(
        [
            "cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
            "-I" + str(HERE / "main/common"),
            str(CORE), str(CLI), "-lm", "-o", str(binary),
        ],
        check=True,
    )
    return binary


def encode_words(z, gain=GAIN):
    i = np.clip(np.rint(np.real(z)), -512, 511).astype(np.int64)
    q = np.clip(np.rint(np.imag(z)), -512, 511).astype(np.int64)
    return (
        (i.astype(np.uint32) & 0x3FF)
        | (((-q).astype(np.uint32) & 0x3FF) << 10)
        | ((gain & 0xFF) << 20)
    )


def decode_words(words):
    def signed10(x):
        x = x.astype(np.int32) & 0x3FF
        return (x ^ 512) - 512

    i = signed10(words)
    q_wire = signed10(words >> 10)
    return i.astype(np.float64) + 1j * (-q_wire).astype(np.float64)


def make_test_tones(rng):
    # A repeatable, non-periodic complex waveform within +/-2.2 MHz.
    freqs = []
    while len(freqs) < 31:
        f = rng.uniform(-2.2e6, 2.2e6)
        if abs(f) < 1.0e5 or abs(f - PILOT_OFFSET_HZ) < 1.0e5:
            continue
        freqs.append(f)
    amplitudes = rng.uniform(0.65, 1.35, len(freqs))
    phases = rng.uniform(-math.pi, math.pi, len(freqs))
    return np.asarray(freqs), amplitudes, phases


def data_wave(t, tones):
    freqs, amplitudes, phases = tones
    result = np.zeros(len(t), dtype=np.complex128)
    for f, amplitude, phase in zip(freqs, amplitudes, phases):
        result += amplitude * np.exp(1j * (2 * np.pi * f * t + phase))
    return result


def capture(rng, fs_nom, epsilon_ppm, lo_phase, tones, pilot_phase):
    fs = fs_nom * (1.0 + epsilon_ppm * 1e-6)
    t = np.arange(N) / fs
    data = data_wave(t, tones)
    data *= DATA_RMS_COUNTS / np.sqrt(np.mean(np.abs(data) ** 2))
    pilot = PILOT_COUNTS * np.exp(
        1j * (2 * np.pi * PILOT_OFFSET_HZ * t + pilot_phase)
    )
    lo_error = 2 * np.pi * (epsilon_ppm * 1e-6) * LO_NOM_HZ * t
    clean = (pilot + data) * np.exp(1j * lo_phase - 1j * lo_error)
    noise = NOISE_COUNTS * (
        rng.normal(size=N) + 1j * rng.normal(size=N)
    ) / np.sqrt(2.0)
    return encode_words(clean + noise), clean + noise, fs


def run_estimator(binary, words, fs_nom, directory, tag):
    path = Path(directory) / f"{tag}.raw"
    words.astype("<u4").tofile(path)
    proc = subprocess.run(
        [
            str(binary), str(fs_nom), str(PILOT_OFFSET_HZ),
            str(PILOT_RF_HZ), str(path),
        ],
        check=True, capture_output=True, text=True,
    )
    result = json.loads(proc.stdout)
    assert result["ok"], result
    assert 0.0 <= result["clock_scale_ppm"] < 1000.0 or (
        -1000.0 < result["clock_scale_ppm"] <= 0.0
    )
    return result


def resample_complex(z, indices):
    real = np.arange(len(z))
    spline_i = CubicSpline(real, np.real(z), extrapolate=False)
    spline_q = CubicSpline(real, np.imag(z), extrapolate=False)
    return spline_i(indices) + 1j * spline_q(indices)


def remove_pilot(z, fs_nom, offset_hz):
    t = np.arange(len(z)) / fs_nom
    ref = np.exp(1j * 2 * np.pi * offset_hz * t)
    amplitude = np.vdot(ref, z) / len(z)
    return z - amplitude * ref, amplitude


def correlate(a, b):
    return abs(np.vdot(a, b)) / np.sqrt(np.vdot(a, a).real * np.vdot(b, b).real)


def align_and_measure(raw_a, raw_b, est_a, est_b, truth_a, truth_b, fs_nom):
    eps_a = est_a["clock_scale_ppm"] * 1e-6
    eps_b = est_b["clock_scale_ppm"] * 1e-6

    # Baseline: same sample index, no correction, pilot removed locally.
    base_a = decode_words(raw_a)
    base_b = decode_words(raw_b)
    t = np.arange(N) / fs_nom
    ref_a = np.exp(
        1j * 2 * np.pi * (PILOT_OFFSET_HZ + est_a["freq_offset_hz"]) * t
    )
    reference_a = np.vdot(ref_a, base_a) / N
    ref_b = np.exp(
        1j * 2 * np.pi * (PILOT_OFFSET_HZ + est_b["freq_offset_hz"]) * t
    )
    reference_b = np.vdot(ref_b, base_b) / N
    data_base_a = base_a - reference_a * ref_a
    data_base_b = base_b - reference_b * ref_b
    raw_data_correlation = correlate(data_base_a, data_base_b)

    # Apply the firmware estimate: resample BOTH streams onto a common nominal
    # time grid, remove the LO frequency error, then set pilot phase to zero.
    factor_a = 1.0 + eps_a
    factor_b = 1.0 + eps_b
    usable = int(math.floor((N - 3) / max(factor_a, factor_b))) - 20
    m = np.arange(20, usable)
    a_nom = resample_complex(base_a, m * factor_a)
    b_nom = resample_complex(base_b, m * factor_b)
    t_nom = m / fs_nom
    a_aligned = a_nom * np.exp(
        1j * (2 * np.pi * eps_a * LO_NOM_HZ * t_nom - est_a["phase_rad"])
    )
    b_aligned = b_nom * np.exp(
        1j * (2 * np.pi * eps_b * LO_NOM_HZ * t_nom - est_b["phase_rad"])
    )

    # Diagnostic baseline that removes phase/LO error but does not resample.
    # It isolates the timing (sample-clock) correction from phase correction.
    t_phase = np.arange(20, usable) / fs_nom
    phase_only_a = base_a[20:usable] * np.exp(
        1j * (2 * np.pi * eps_a * LO_NOM_HZ * t_phase
              - est_a["phase_rad"])
    )
    phase_only_b = base_b[20:usable] * np.exp(
        1j * (2 * np.pi * eps_b * LO_NOM_HZ * t_phase
              - est_b["phase_rad"])
    )

    a_data, a_pilot = remove_pilot(a_aligned, fs_nom, PILOT_OFFSET_HZ)
    b_data, b_pilot = remove_pilot(b_aligned, fs_nom, PILOT_OFFSET_HZ)
    # The phase-only streams retain a pilot-offset frequency error because
    # their sample-clocking error is still present. Remove it at its measured
    # digital frequency so this baseline measures timing, not residual pilot.
    phase_data_a = phase_only_a - (
        np.vdot(
            np.exp(
                1j * 2 * np.pi
                * (PILOT_OFFSET_HZ
                   + est_a["freq_offset_hz"] + eps_a * LO_NOM_HZ)
                * t_phase
            ),
            phase_only_a,
        )
        / len(t_phase)
    ) * np.exp(
        1j * 2 * np.pi
        * (PILOT_OFFSET_HZ + est_a["freq_offset_hz"] + eps_a * LO_NOM_HZ)
        * t_phase
    )
    phase_data_b = phase_only_b - (
        np.vdot(
            np.exp(
                1j * 2 * np.pi
                * (PILOT_OFFSET_HZ
                   + est_b["freq_offset_hz"] + eps_b * LO_NOM_HZ)
                * t_phase
            ),
            phase_only_b,
        )
        / len(t_phase)
    ) * np.exp(
        1j * 2 * np.pi
        * (PILOT_OFFSET_HZ + est_b["freq_offset_hz"] + eps_b * LO_NOM_HZ)
        * t_phase
    )
    phase_only_data_correlation = correlate(phase_data_a, phase_data_b)
    aligned_data_correlation = correlate(a_data, b_data)
    full_correlation = correlate(a_aligned, b_aligned)
    aligned_a_rms = np.sqrt(np.mean(np.abs(a_aligned) ** 2))
    error = a_aligned - b_aligned
    rms_error = np.sqrt(np.mean(np.abs(error) ** 2))
    residual_pilot_phase_deg = math.degrees(
        np.angle(a_pilot * np.conj(b_pilot))
    )
    duration_s = (t_nom[-1] - t_nom[0])
    relative_clock_error_ppm = (
        (eps_b - eps_a) - (truth_b - truth_a) * 1e-6
    ) * 1e6
    timing_error_ns = abs(relative_clock_error_ppm) * 1e-6 * duration_s * 1e9
    return {
        "raw_data_correlation": raw_data_correlation,
        "phase_only_data_correlation": phase_only_data_correlation,
        "aligned_data_correlation": aligned_data_correlation,
        "aligned_full_correlation": full_correlation,
        "aligned_rms_error_over_a_rms": rms_error / aligned_a_rms,
        "residual_pilot_phase_deg": residual_pilot_phase_deg,
        "relative_clock_error_ppm": relative_clock_error_ppm,
        "relative_timing_error_across_capture_ns": timing_error_ns,
        "comparison_samples": len(m),
        "comparison_duration_us": duration_s * 1e6,
    }


def save_figure(trials):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, (clock_ax, corr_ax) = plt.subplots(
        2, 1, figsize=(11.5, 7.2), sharex=True,
        gridspec_kw={"height_ratios": [1.0, 1.15]},
    )
    labels = []
    x = np.arange(len(trials))
    colors = {80.0: "#1f77b4", 40.0: "#2ca02c", 16.0: "#d62728"}
    markers = {80.0: "o", 40.0: "s", 16.0: "^"}
    for rate in (80.0, 40.0, 16.0):
        selected = [i for i, t in enumerate(trials) if t["rate_msps"] == rate]
        error_a = [trials[i]["clock_ppm_error"]["A"] * 1000 for i in selected]
        error_b = [trials[i]["clock_ppm_error"]["B"] * 1000 for i in selected]
        clock_ax.plot(
            np.asarray(selected), error_a, markers[rate] + "-",
            color=colors[rate], label=f"{rate:g} MS/s node A",
        )
        clock_ax.plot(
            np.asarray(selected), error_b, markers[rate] + "--",
            color=colors[rate], alpha=0.65, label=f"{rate:g} MS/s node B",
        )
    clock_ax.axhline(0, color="black", linewidth=0.7)
    clock_ax.set_ylabel("estimated − true clock error (ppb)")
    clock_ax.set_title(
        "C3 raw-IQ pilot algorithm: host simulation with independent crystals"
    )
    clock_ax.grid(True, alpha=0.3)
    clock_ax.legend(ncol=3, fontsize=8)
    for i, trial in enumerate(trials):
        labels.append(f"{trial['rate_msps']:g}M\n{trial['seed']}")
    corr_ax.bar(
        x - 0.2, [t["phase_only_data_correlation"] for t in trials],
        width=0.4, color="#b0b0b0", label="phase/LO correction, no resampling",
    )
    corr_ax.bar(
        x + 0.2, [t["aligned_data_correlation"] for t in trials],
        width=0.4, color="#4c72b0", label="full clock + phase alignment",
    )
    corr_ax.set_ylim(0.94, 1.0)
    corr_ax.set_ylabel("data-only normalized correlation")
    corr_ax.set_xlabel("rate and trial")
    corr_ax.set_xticks(x, labels, fontsize=7)
    corr_ax.grid(True, axis="y", alpha=0.3)
    corr_ax.legend(fontsize=8, loc="lower right")
    fig.text(
        0.01, 0.01,
        "Simulation only. Both captures were given the same true start time; "
        "the estimator does not solve an unsynchronised absolute trigger epoch.",
        fontsize=8, color="#444444",
    )
    fig.tight_layout(rect=[0, 0.03, 1, 1])
    fig.savefig(FIGURE, dpi=170)
    plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    trials = []
    with tempfile.TemporaryDirectory(prefix="c3-iq-align-") as directory:
        binary = compile_cli(directory)
        seeds = [101, 211, 307, 401]
        clock_pairs = [
            (7.5, -12.5),
            (19.0, -17.0),
            (-9.0, 22.0),
            (-24.0, -11.0),
        ]
        for fs_nom in (80e6, 40e6, 16e6):
            for seed, (ppm_a, ppm_b) in zip(seeds, clock_pairs):
                rng = np.random.default_rng(seed + RATE_CODES[fs_nom])
                tones = make_test_tones(rng)
                pilot_phase = rng.uniform(-math.pi, math.pi)
                lo_phase_a = rng.uniform(-math.pi, math.pi)
                lo_phase_b = rng.uniform(-math.pi, math.pi)
                words_a, _, _ = capture(
                    rng, fs_nom, ppm_a, lo_phase_a, tones, pilot_phase
                )
                words_b, _, _ = capture(
                    rng, fs_nom, ppm_b, lo_phase_b, tones, pilot_phase
                )
                est_a = run_estimator(
                    binary, words_a, fs_nom, directory, f"a_{fs_nom:g}_{seed}"
                )
                est_b = run_estimator(
                    binary, words_b, fs_nom, directory, f"b_{fs_nom:g}_{seed}"
                )
                measured = align_and_measure(
                    words_a, words_b, est_a, est_b, ppm_a, ppm_b, fs_nom
                )
                trials.append(
                    {
                        "rate_msps": fs_nom / 1e6,
                        "samples": N,
                        "seed": seed,
                        "nominal_capture_us": N / fs_nom * 1e6,
                        "clock_ppm_true": {"A": ppm_a, "B": ppm_b},
                        "clock_ppm_est": {
                            "A": est_a["clock_scale_ppm"],
                            "B": est_b["clock_scale_ppm"],
                        },
                        "clock_ppm_error": {
                            "A": est_a["clock_scale_ppm"] - ppm_a,
                            "B": est_b["clock_scale_ppm"] - ppm_b,
                        },
                        "phase_error_rad": {
                            "A": est_a["phase_rad"]
                            - (pilot_phase + lo_phase_a),
                            "B": est_b["phase_rad"]
                            - (pilot_phase + lo_phase_b),
                        },
                        "estimator": {
                            "A": {
                                key: est_a[key]
                                for key in (
                                    "freq_offset_hz", "phase_rms_rad",
                                    "freq_stderr_hz", "snr_db",
                                )
                            },
                            "B": {
                                key: est_b[key]
                                for key in (
                                    "freq_offset_hz", "phase_rms_rad",
                                    "freq_stderr_hz", "snr_db",
                                )
                            },
                        },
                        **measured,
                    }
                )

    clock_errors = [
        abs(trial["clock_ppm_error"][node])
        for trial in trials
        for node in ("A", "B")
    ]
    phase_errors = [
        abs(math.atan2(
            math.sin(trial["phase_error_rad"][node]),
            math.cos(trial["phase_error_rad"][node]),
        ))
        for trial in trials
        for node in ("A", "B")
    ]
    summary = {
        "status": (
            "host simulation only; ESP-IDF target build and physical C3 "
            "captures have not been run"
        ),
        "model": {
            "samples_per_capture": N,
            "sample_rates_msps": [80.0, 40.0, 16.0],
            "lo_nominal_hz": LO_NOM_HZ,
            "pilot_offset_hz": PILOT_OFFSET_HZ,
            "pilot_rf_hz": PILOT_RF_HZ,
            "pilot_counts": PILOT_COUNTS,
            "test_waveform_rms_counts": DATA_RMS_COUNTS,
            "noise_counts_per_iq_component_rms": NOISE_COUNTS,
            "quantization_bits": 10,
            "test_bandwidth_hz": 4.4e6,
            "capture_start": (
                "common true start for both nodes in the alignment check; "
                "absolute trigger epoch is not estimated by this estimator"
            ),
            "clock_ppm_pairs": clock_pairs,
            "trials": len(trials),
        },
        "summary": {
            "max_abs_clock_error_ppm": max(clock_errors),
            "rms_clock_error_ppm": math.sqrt(
                sum(x * x for x in clock_errors) / len(clock_errors)
            ),
            "max_abs_phase_error_rad": max(phase_errors),
            "min_aligned_data_correlation": min(
                t["aligned_data_correlation"] for t in trials
            ),
            "max_aligned_data_correlation": max(
                t["aligned_data_correlation"] for t in trials
            ),
            "min_raw_data_correlation": min(
                t["raw_data_correlation"] for t in trials
            ),
            "min_phase_only_data_correlation": min(
                t["phase_only_data_correlation"] for t in trials
            ),
            "max_phase_only_data_correlation": max(
                t["phase_only_data_correlation"] for t in trials
            ),
            "max_relative_clock_error_ppm": max(
                abs(t["relative_clock_error_ppm"]) for t in trials
            ),
            "max_relative_timing_error_across_capture_ns": max(
                t["relative_timing_error_across_capture_ns"] for t in trials
            ),
            "max_residual_pilot_phase_deg": max(
                abs(t["residual_pilot_phase_deg"]) for t in trials
            ),
        },
        "trials": trials,
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    save_figure(trials)
    print(json.dumps(summary["summary"], indent=2))
    print(f"wrote {OUT / 'summary.json'}")
    print(f"wrote {FIGURE}")


if __name__ == "__main__":
    main()
