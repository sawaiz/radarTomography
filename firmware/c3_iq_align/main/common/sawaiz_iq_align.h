/* SPDX-License-Identifier: GPL-3.0-or-later */
/*
 * SAWAIZ C3 IQ pilot estimator.
 *
 * Portable C core shared by the ESP32-C3 diagnostic firmware and the host
 * simulation. It measures a known CW pilot in an ESP-SDR raw C3 capture and
 * reports the phase at sample zero plus the residual frequency/clock error.
 * It is not a packet receiver, a decoder, or a line-rate streaming path.
 */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#define SAWAIZ_IQ_ALIGN_MIN_SAMPLES 512u
#define SAWAIZ_IQ_ALIGN_MAX_SAMPLES 16380u
#define SAWAIZ_IQ_ALIGN_MIN_ABS_PILOT_HZ 100000.0
#define SAWAIZ_IQ_ALIGN_MAX_ABS_PILOT_HZ 5000000.0

typedef enum {
    SAWAIZ_IQ_ALIGN_OK = 0,
    SAWAIZ_IQ_ALIGN_E_ARG,
    SAWAIZ_IQ_ALIGN_E_SAMPLES,
    SAWAIZ_IQ_ALIGN_E_PILOT,
    SAWAIZ_IQ_ALIGN_E_GAIN_CHANGED,
    SAWAIZ_IQ_ALIGN_E_NO_CARRIER,
    SAWAIZ_IQ_ALIGN_E_WEAK,
    SAWAIZ_IQ_ALIGN_E_ALIAS,
} sawaiz_iq_align_status_t;

typedef struct {
    unsigned samples;
    double sample_rate_hz;   /* Nominal rate used to number the samples. */
    double pilot_offset_hz;  /* Signed nominal baseband pilot offset. */
    double pilot_rf_hz;      /* Known absolute pilot frequency, or 0 if unknown. */
} sawaiz_iq_align_config_t;

typedef struct {
    bool gain_changed;
    bool clipped;
    bool alias_suspect;
    unsigned samples;
    unsigned blocks;
    unsigned block_length;
    unsigned clipped_samples;
    unsigned gain_changes;
    unsigned gain_index;
    double phase_rad;        /* Pilot phase at sample zero, wrapped to [-pi, pi]. */
    double freq_offset_hz;   /* Residual in nominal time, relative to pilot_offset_hz. */
    double phase_rms_rad;    /* Residual of the unwrapped block-phase fit. */
    double freq_stderr_hz;   /* Formal 1-sigma slope uncertainty. */
    double snr_db;           /* Pilot power / residual power, capped at 300 dB. */
    double clock_scale_ppm;  /* -freq_offset/(pilot_rf+freq_offset), shared-reference model. */
    double max_step_rad;     /* Largest unwrapped adjacent-block phase step. */
} sawaiz_iq_align_result_t;

/* Decode one ESP-SDR C3 raw word into standard complex I/Q.
 * The wire/raw second component is -Q, so this returns q = -raw_q. */
void sawaiz_iq_align_decode_sample(uint32_t word, int *i, int *q);

/* Estimate the pilot trajectory. On failure, out is zeroed.
 * The caller must use a fixed gain; changing gain bits invalidate the fit. */
sawaiz_iq_align_status_t sawaiz_iq_align_estimate(
    const uint32_t *words,
    unsigned samples,
    const sawaiz_iq_align_config_t *config,
    sawaiz_iq_align_result_t *out);

/* Shared-reference estimate from the residual digital frequency.
 * Returns NAN when the inputs cannot support the conversion. This is only
 * valid when the LO and ADC sample clock share the same reference crystal. */
double sawaiz_iq_align_clock_ppm(double freq_offset_hz, double pilot_rf_hz);

const char *sawaiz_iq_align_status_name(sawaiz_iq_align_status_t status);
