/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "sawaiz_iq_align.h"

#include <assert.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define PI 3.14159265358979323846264338327950288

static uint64_t rng_state = 0x9e3779b97f4a7c15ull;

static uint32_t rng32(void)
{
    uint64_t x = rng_state;
    x ^= x >> 12;
    x ^= x << 25;
    x ^= x >> 27;
    rng_state = x;
    return (uint32_t)((x * 0x2545f4914f6cdd1dull) >> 32);
}

static double uniform01(void)
{
    return (rng32() >> 8) * (1.0 / 16777216.0);
}

static double gaussian(void)
{
    double u = uniform01();
    if (u < 1e-15)
        u = 1e-15;
    return sqrt(-2.0 * log(u)) * cos(2.0 * PI * uniform01());
}

static int clamp10(int value)
{
    if (value > 511)
        return 511;
    if (value < -512)
        return -512;
    return value;
}

static uint32_t encode(double i, double q_standard, unsigned gain)
{
    int ii = clamp10((int)llround(i));
    int qq = clamp10((int)llround(q_standard));
    unsigned i_bits = (unsigned)ii & 0x3ffu;
    unsigned q_wire = (unsigned)(-qq) & 0x3ffu; /* C3 wire sends (I, -Q). */
    return i_bits | (q_wire << 10) | ((gain & 0xffu) << 20);
}

static void make_pilot(uint32_t *words, unsigned n, double fs,
                       double pilot, double frequency_offset, double phase0,
                       double amplitude, double noise_sigma, unsigned gain)
{
    for (unsigned j = 0; j < n; ++j) {
        double t = (double)j / fs;
        double angle = 2.0 * PI * (pilot + frequency_offset) * t + phase0;
        double i = amplitude * cos(angle) + noise_sigma * gaussian();
        double q = amplitude * sin(angle) + noise_sigma * gaussian();
        words[j] = encode(i, q, gain);
    }
}

static void test_wave(double fs, unsigned n, double pilot, double phase0,
                      double delta_hz, double amplitude, double noise_sigma)
{
    uint32_t *words = calloc(n, sizeof(*words));
    assert(words);
    make_pilot(words, n, fs, pilot, delta_hz, phase0, amplitude,
               noise_sigma, 37);
    sawaiz_iq_align_config_t cfg = {
        .samples = n,
        .sample_rate_hz = fs,
        .pilot_offset_hz = pilot,
        .pilot_rf_hz = 2.41325e9,
    };
    sawaiz_iq_align_result_t r;
    sawaiz_iq_align_status_t status =
        sawaiz_iq_align_estimate(words, n, &cfg, &r);
    if (status != SAWAIZ_IQ_ALIGN_OK) {
        fprintf(stderr, "fs=%.0f n=%u status=%s\n", fs, n,
                sawaiz_iq_align_status_name(status));
    }
    assert(status == SAWAIZ_IQ_ALIGN_OK);
    assert(r.samples == n && r.blocks >= 8 && r.blocks <= 256);
    assert(r.block_length >= 32);
    assert(!r.gain_changed && !r.alias_suspect);
    double phase_error = atan2(sin(r.phase_rad - phase0),
                               cos(r.phase_rad - phase0));
    double tolerance = noise_sigma > 0.0 ? 0.03 : 0.006;
    double frequency_tolerance = noise_sigma > 0.0 ? 80.0 : 20.0;
    if (n < 4096) {
        tolerance *= 2.5;
        frequency_tolerance *= 2.5;
    }
    if (fabs(phase_error) > tolerance || fabs(r.freq_offset_hz - delta_hz) >
                                            frequency_tolerance) {
        fprintf(stderr,
                "fs=%.0f n=%u phase %.6f/expected %.6f freq %.3f/expected %.3f "
                "rms %.5f stderr %.3f snr %.2f\n",
                fs, n, r.phase_rad, phase0, r.freq_offset_hz, delta_hz,
                r.phase_rms_rad, r.freq_stderr_hz, r.snr_db);
    }
    assert(fabs(phase_error) <= tolerance);
    assert(fabs(r.freq_offset_hz - delta_hz) <= frequency_tolerance);
    assert(r.phase_rms_rad >= 0.0 && isfinite(r.phase_rms_rad));
    if (!(r.snr_db > 20.0 && r.snr_db <= 300.0)) {
        fprintf(stderr, "unexpected SNR %.3f at fs=%.0f n=%u sigma=%.2f "
                        "phase %.6f freq %.3f rms %.6f\n",
                r.snr_db, fs, n, noise_sigma, r.phase_rad,
                r.freq_offset_hz, r.phase_rms_rad);
    }
    assert(r.snr_db > 20.0 && r.snr_db <= 300.0);
    double expected_ppm =
        -1e6 * delta_hz / (cfg.pilot_rf_hz + delta_hz);
    assert(fabs(r.clock_scale_ppm - expected_ppm) < 0.1);
    assert((r.clock_scale_ppm < 0.0) == (delta_hz > 0.0));
    free(words);
}

static void test_decode(void)
{
    /* Standard (I, Q) = (-3, 250) is stored as I=-3, wire Q=-250. */
    int i, q;
    sawaiz_iq_align_decode_sample((unsigned)(-3 & 0x3ff) |
                                     ((unsigned)(-250 & 0x3ff) << 10),
                                 &i, &q);
    assert(i == -3 && q == 250);
    sawaiz_iq_align_decode_sample(0x3ffu | (0x3ffu << 10), &i, &q);
    assert(i == -1 && q == 1);
}

int main(void)
{
    test_decode();

    /* Quantized, noiseless pilots at all supported C3 rates. */
    static const double rates[] = {80e6, 40e6, 16e6};
    for (unsigned j = 0; j < sizeof(rates) / sizeof(rates[0]); ++j) {
        test_wave(rates[j], 16380, 500000.0, 0.73, 2700.0, 120.0, 0.0);
        test_wave(rates[j], 16380, -1500000.0, -2.91, -3400.0, 95.0, 0.0);
        test_wave(rates[j], 16380, 2200000.0, 2.50, 1800.0, 100.0, 2.5);
        test_wave(rates[j], 2048, 500000.0, -1.10, -900.0, 90.0, 2.0);
    }

    uint32_t *words = calloc(16380, sizeof(*words));
    assert(words);
    make_pilot(words, 16380, 40e6, 500000.0, 800.0, 0.1, 100.0, 0.0, 17);
    sawaiz_iq_align_config_t cfg = {
        .samples = 16380,
        .sample_rate_hz = 40e6,
        .pilot_offset_hz = 500000.0,
        .pilot_rf_hz = 2.413e9,
    };
    sawaiz_iq_align_result_t r;
    assert(sawaiz_iq_align_estimate(words, 16380, &cfg, &r) ==
           SAWAIZ_IQ_ALIGN_OK);

    /* Gain changes invalidate the trajectory even if the phase looks clean. */
    words[900] = (words[900] & 0xfffffu) | (20u << 20);
    assert(sawaiz_iq_align_estimate(words, 16380, &cfg, &r) ==
           SAWAIZ_IQ_ALIGN_E_GAIN_CHANGED);
    assert(r.gain_changed && r.gain_changes == 1);
    words[900] = (words[900] & 0xfffffu) | (17u << 20);

    /* Full-scale samples are reported but do not silently disappear. */
    words[5] = 0x200u | (0x200u << 10) | (17u << 20);
    assert(sawaiz_iq_align_estimate(words, 16380, &cfg, &r) ==
           SAWAIZ_IQ_ALIGN_OK);
    assert(r.clipped && r.clipped_samples == 1);
    make_pilot(words, 16380, 40e6, 500000.0, 800.0, 0.1, 100.0, 0.0, 17);

    /* A residual beyond the adjacent-block unwrap range is rejected. */
    make_pilot(words, 16380, 40e6, 1.0e6, 100000.0, 0.0, 100.0, 0.0, 17);
    cfg.pilot_offset_hz = 1.0e6;
    assert(sawaiz_iq_align_estimate(words, 16380, &cfg, &r) ==
           SAWAIZ_IQ_ALIGN_E_ALIAS);
    assert(r.alias_suspect);

    /* Input validation. */
    memset(&r, 0xff, sizeof(r));
    assert(sawaiz_iq_align_estimate(NULL, 16380, &cfg, &r) ==
           SAWAIZ_IQ_ALIGN_E_ARG);
    assert(sawaiz_iq_align_estimate(words, 16380, NULL, &r) ==
           SAWAIZ_IQ_ALIGN_E_ARG);
    assert(sawaiz_iq_align_estimate(words, 511, &cfg, &r) ==
           SAWAIZ_IQ_ALIGN_E_SAMPLES);
    assert(sawaiz_iq_align_estimate(words, 16381, &cfg, &r) ==
           SAWAIZ_IQ_ALIGN_E_SAMPLES);
    cfg.pilot_offset_hz = 0.0;
    assert(sawaiz_iq_align_estimate(words, 16380, &cfg, &r) ==
           SAWAIZ_IQ_ALIGN_E_PILOT);
    cfg.pilot_offset_hz = 90000.0;
    assert(sawaiz_iq_align_estimate(words, 16380, &cfg, &r) ==
           SAWAIZ_IQ_ALIGN_E_PILOT);
    cfg.pilot_offset_hz = 8.0e6;
    assert(sawaiz_iq_align_estimate(words, 16380, &cfg, &r) ==
           SAWAIZ_IQ_ALIGN_E_PILOT);
    assert(isnan(sawaiz_iq_align_clock_ppm(1000.0, 0.0)));
    assert(isnan(sawaiz_iq_align_clock_ppm(1000.0, -1000.0)));

    /* Noise-only data must not be accepted as a pilot. */
    for (unsigned j = 0; j < 16380; ++j) {
        double i = 30.0 * gaussian();
        double q = 30.0 * gaussian();
        words[j] = encode(i, q, 17);
    }
    cfg.pilot_offset_hz = 500000.0;
    cfg.pilot_rf_hz = 2.413e9;
    sawaiz_iq_align_status_t noise_status =
        sawaiz_iq_align_estimate(words, 16380, &cfg, &r);
    assert(noise_status == SAWAIZ_IQ_ALIGN_E_WEAK ||
           noise_status == SAWAIZ_IQ_ALIGN_E_ALIAS);
    free(words);
    puts("PASS: C3 IQ pilot decode, all rates, clock ppm, gain/clip guards, "
         "alias and invalid-input checks");
    return 0;
}
