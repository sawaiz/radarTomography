/* SPDX-License-Identifier: GPL-3.0-or-later */
/*
 * Portable raw-I/Q TX->RX->TX phase-continuity and picosecond-timing helpers.
 *
 * Uses the same ESP32-C3 10-bit raw word layout as sawaiz_iq_align.h:
 *   bits  0..9  : signed 10-bit I
 *   bits 10..19 : signed 10-bit (-Q_wire)  =>  standard complex I + jQ = I - jQ_wire
 *   bits 20..27 : gain byte
 *
 * All timing outputs distinguish carrier-phase-equivalent time (wrap-ambiguous
 * to 1 RF cycle) from absolute group/epoch delay measured with a wideband
 * waveform or opposite-slope chirp.
 */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    SAWAIZ_TXRX_OK = 0,
    SAWAIZ_TXRX_E_ARG,
    SAWAIZ_TXRX_E_SAMPLES,
    SAWAIZ_TXRX_E_GAIN_CHANGED,
    SAWAIZ_TXRX_E_NO_GAP,
    SAWAIZ_TXRX_E_SHORT_SEGMENT,
    SAWAIZ_TXRX_E_WEAK,
    SAWAIZ_TXRX_E_ALIAS,
} sawaiz_txrx_status_t;

typedef struct {
    unsigned samples;
    double sample_rate_hz;
    double carrier_offset_hz;   /* nominal CW baseband offset seen by observer */
    double carrier_rf_hz;       /* absolute RF frequency (for ps conversion) */
    double gap_threshold_frac;  /* fraction of peak envelope marking RX dwell (0 => 0.25) */
    unsigned guard_samples;     /* samples skipped on each side of dwell edge (0 => 16) */
} sawaiz_txrx_config_t;

typedef struct {
    unsigned gap_start;
    unsigned gap_end;           /* exclusive */
    unsigned gap_samples;
    double gap_duration_us;
    unsigned pre_samples;
    unsigned post_samples;
    double pre_phase_rad;       /* fitted phase at sample 0 */
    double pre_freq_hz;         /* residual frequency relative to carrier_offset_hz */
    double pre_phase_rms_rad;
    double post_phase_rad;      /* measured phase extrapolated to sample 0 */
    double post_freq_hz;
    double delta_phase_rad;     /* wrapped: post - extrapolated(pre) at mid-post */
    double delta_phase_deg;
    double equiv_time_ps;       /* delta_phase_rad / (2*pi*carrier_rf_hz) * 1e12 */
    double freq_drift_hz;       /* post_freq_hz - pre_freq_hz */
    double pre_snr_db;
    double post_snr_db;
    unsigned gain_index;
    unsigned gain_changes;
    unsigned clipped_samples;
    bool gain_changed;
    bool clipped;
} sawaiz_txrx_result_t;

typedef struct {
    double freq_offset_hz;      /* common CFO = 0.5 * (f_up + f_dn) */
    double delay_s;             /* path/trigger delay = (f_up - f_dn) / (2 * slope) */
    double delay_ps;            /* delay_s * 1e12 */
    double f_up_hz;
    double f_dn_hz;
    double up_snr_db;
    double dn_snr_db;
} sawaiz_chirp_timing_t;

const char *sawaiz_txrx_status_name(sawaiz_txrx_status_t status);

/* Analyze one continuous raw-I/Q observer burst containing a TX->RX->TX event. */
sawaiz_txrx_status_t sawaiz_txrx_measure_jump(
    const uint32_t *words,
    unsigned samples,
    const sawaiz_txrx_config_t *config,
    sawaiz_txrx_result_t *out);

/* Opposite-slope linear-chirp dechirp discriminator (A17 S10).
 * Separates frequency offset (delta_f) from apparent path/trigger delay (tau):
 *   f_up = delta_f + k * tau,  f_dn = delta_f - k * tau.
 * Input arrays are already dechirped complex baseband I/Q (interleaved or split).
 */
sawaiz_txrx_status_t sawaiz_chirp_separate_delay_cfo(
    const double *up_i, const double *up_q, unsigned n_up,
    const double *dn_i, const double *dn_q, unsigned n_dn,
    double sample_rate_hz,
    double chirp_slope_hz_per_s,
    sawaiz_chirp_timing_t *out);

#ifdef __cplusplus
}
#endif
