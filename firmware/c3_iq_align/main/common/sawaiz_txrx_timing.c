/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "sawaiz_txrx_timing.h"
#include "sawaiz_iq_align.h"

#include <math.h>
#include <string.h>

#define SAWAIZ_PI 3.14159265358979323846264338327950288
#define SAWAIZ_MAX_SEG_BLOCKS 256u

static double wrap_pi(double angle)
{
    if (!isfinite(angle))
        return angle;
    angle = fmod(angle + SAWAIZ_PI, 2.0 * SAWAIZ_PI);
    if (angle < 0.0)
        angle += 2.0 * SAWAIZ_PI;
    return angle - SAWAIZ_PI;
}

const char *sawaiz_txrx_status_name(sawaiz_txrx_status_t status)
{
    switch (status) {
    case SAWAIZ_TXRX_OK:
        return "ok";
    case SAWAIZ_TXRX_E_ARG:
        return "arg";
    case SAWAIZ_TXRX_E_SAMPLES:
        return "samples";
    case SAWAIZ_TXRX_E_GAIN_CHANGED:
        return "gain_changed";
    case SAWAIZ_TXRX_E_NO_GAP:
        return "no_gap";
    case SAWAIZ_TXRX_E_SHORT_SEGMENT:
        return "short_segment";
    case SAWAIZ_TXRX_E_WEAK:
        return "weak";
    case SAWAIZ_TXRX_E_ALIAS:
        return "alias";
    }
    return "unknown";
}

static sawaiz_txrx_status_t fit_segment(
    const uint32_t *words,
    unsigned start_idx,
    unsigned len,
    double fs,
    double f_nom,
    double *out_phi_at_0,
    double *out_freq_hz,
    double *out_rms_rad,
    double *out_snr_db)
{
    if (len < 128u)
        return SAWAIZ_TXRX_E_SHORT_SEGMENT;

    double mi = 0.0, mq = 0.0;
    for (unsigned j = 0; j < len; ++j) {
        int i, q;
        sawaiz_iq_align_decode_sample(words[start_idx + j], &i, &q);
        mi += (double)i;
        mq += (double)q;
    }
    mi /= (double)len;
    mq /= (double)len;

    /* ~2 us blocks inside each segment handle up to +/-180 kHz residual. */
    unsigned b = (unsigned)llround(fs * 2e-6);
    if (b < 16u)
        b = 16u;
    if (b > len / 8u)
        b = len / 8u;
    unsigned blocks = len / b;
    if (blocks > SAWAIZ_MAX_SEG_BLOCKS) {
        b = (len + SAWAIZ_MAX_SEG_BLOCKS - 1u) / SAWAIZ_MAX_SEG_BLOCKS;
        blocks = len / b;
    }
    if (blocks < 6u)
        return SAWAIZ_TXRX_E_SHORT_SEGMENT;

    const double step = -2.0 * SAWAIZ_PI * f_nom / fs;
    const double sc = cos(step), ss = sin(step);
    double ph[SAWAIZ_MAX_SEG_BLOCKS];
    double total_power = 0.0;

    for (unsigned m = 0; m < blocks; ++m) {
        unsigned off = start_idx + m * b;
        long double th = -2.0L * (long double)SAWAIZ_PI * (long double)f_nom *
                         (long double)off / (long double)fs;
        double wr = cos((double)th), wi = sin((double)th);
        double cr = 0.0, ci = 0.0;
        for (unsigned j = 0; j < b; ++j) {
            int i, q;
            sawaiz_iq_align_decode_sample(words[off + j], &i, &q);
            double zi = (double)i - mi;
            double zq = (double)q - mq;
            total_power += zi * zi + zq * zq;
            cr += zi * wr - zq * wi;
            ci += zi * wi + zq * wr;
            double nr = wr * sc - wi * ss;
            double ni = wr * ss + wi * sc;
            wr = nr;
            wi = ni;
        }
        ph[m] = atan2(ci, cr);
    }
    total_power /= (double)(blocks * b);

    double max_step = 0.0;
    for (unsigned m = 1; m < blocks; ++m) {
        double d = wrap_pi(ph[m] - ph[m - 1]);
        if (fabs(d) > max_step)
            max_step = fabs(d);
        ph[m] = ph[m - 1] + d;
    }
    if (max_step > 0.75 * SAWAIZ_PI)
        return SAWAIZ_TXRX_E_ALIAS;

    /* Shift time origin to segment start during regression for precision. */
    double sx = 0.0, sy = 0.0, sxx = 0.0, sxy = 0.0;
    const double t0_abs = (double)start_idx / fs;
    for (unsigned m = 0; m < blocks; ++m) {
        double t_rel = ((double)m * b + 0.5 * ((double)b - 1.0)) / fs;
        sx += t_rel;
        sy += ph[m];
        sxx += t_rel * t_rel;
        sxy += t_rel * ph[m];
    }
    double n = (double)blocks;
    double denom = n * sxx - sx * sx;
    if (!(denom > 0.0) || !isfinite(denom))
        return SAWAIZ_TXRX_E_WEAK;
    double slope = (n * sxy - sx * sy) / denom;
    double intercept_rel = (sy - slope * sx) / n;
    double rss = 0.0;
    for (unsigned m = 0; m < blocks; ++m) {
        double t_rel = ((double)m * b + 0.5 * ((double)b - 1.0)) / fs;
        double r = ph[m] - (intercept_rel + slope * t_rel);
        rss += r * r;
    }
    double df = slope / (2.0 * SAWAIZ_PI);
    /* Extrapolated phase at absolute sample 0: intercept_rel - slope * t0_abs */
    *out_phi_at_0 = intercept_rel - slope * t0_abs;
    *out_freq_hz = df;
    *out_rms_rad = sqrt(rss / n);

    /* De-rotated SNR to avoid sinc roll-off bias at large crystal offsets. */
    double fstep = -2.0 * SAWAIZ_PI * (f_nom + df) / fs;
    double fc = cos(fstep), fs_ = sin(fstep);
    long double th0 = -2.0L * (long double)SAWAIZ_PI * (long double)(f_nom + df) *
                      (long double)start_idx / (long double)fs;
    double wr = cos((double)th0), wi = sin((double)th0);
    double pr = 0.0, pi = 0.0;
    unsigned used = blocks * b;
    for (unsigned j = 0; j < used; ++j) {
        int i, q;
        sawaiz_iq_align_decode_sample(words[start_idx + j], &i, &q);
        double zi = (double)i - mi;
        double zq = (double)q - mq;
        pr += zi * wr - zq * wi;
        pi += zi * wi + zq * wr;
        double nr = wr * fc - wi * fs_;
        double ni = wr * fs_ + wi * fc;
        wr = nr;
        wi = ni;
    }
    double amp = hypot(pr, pi) / (double)used;
    double sig_p = amp * amp;
    double noi_p = total_power - sig_p;
    if (noi_p < total_power * 1e-15)
        noi_p = total_power * 1e-15;
    double snr = 10.0 * log10(sig_p / noi_p);
    *out_snr_db = isfinite(snr) ? (snr > 300.0 ? 300.0 : snr) : 300.0;
    if (*out_snr_db < 3.0)
        return SAWAIZ_TXRX_E_WEAK;
    return SAWAIZ_TXRX_OK;
}

sawaiz_txrx_status_t sawaiz_txrx_measure_jump(
    const uint32_t *words,
    unsigned samples,
    const sawaiz_txrx_config_t *config,
    sawaiz_txrx_result_t *out)
{
    if (!out)
        return SAWAIZ_TXRX_E_ARG;
    memset(out, 0, sizeof(*out));
    if (!words || !config || !isfinite(config->sample_rate_hz) ||
        config->sample_rate_hz <= 0.0 || !isfinite(config->carrier_rf_hz) ||
        config->carrier_rf_hz <= 0.0)
        return SAWAIZ_TXRX_E_ARG;
    if (samples < 1024u || samples > SAWAIZ_IQ_ALIGN_MAX_SAMPLES)
        return SAWAIZ_TXRX_E_SAMPLES;

    unsigned gain0 = (words[0] >> 20) & 0xffu;
    unsigned gain_changes = 0, clipped = 0;
    double sum_i = 0.0, sum_q = 0.0;
    for (unsigned j = 0; j < samples; ++j) {
        if (((words[j] >> 20) & 0xffu) != gain0)
            ++gain_changes;
        int i, q;
        sawaiz_iq_align_decode_sample(words[j], &i, &q);
        sum_i += (double)i;
        sum_q += (double)q;
        if (i <= -512 || i >= 511 || q <= -512 || q >= 511)
            ++clipped;
    }
    out->gain_index = gain0;
    out->gain_changes = gain_changes;
    out->gain_changed = gain_changes != 0;
    out->clipped_samples = clipped;
    out->clipped = clipped != 0;
    if (gain_changes)
        return SAWAIZ_TXRX_E_GAIN_CHANGED;

    double mi = sum_i / (double)samples;
    double mq = sum_q / (double)samples;

    /* Smooth envelope in 16-sample windows to detect the quiet RX dwell. */
    const unsigned win = 16u;
    unsigned nw = samples / win;
    double peak_env = 0.0;
    for (unsigned w = 0; w < nw; ++w) {
        double p = 0.0;
        for (unsigned j = 0; j < win; ++j) {
            int i, q;
            sawaiz_iq_align_decode_sample(words[w * win + j], &i, &q);
            double zi = (double)i - mi;
            double zq = (double)q - mq;
            p += zi * zi + zq * zq;
        }
        double env = sqrt(p / (double)win);
        if (env > peak_env)
            peak_env = env;
    }
    if (peak_env <= 1e-6)
        return SAWAIZ_TXRX_E_WEAK;

    double frac = config->gap_threshold_frac > 0.0 ? config->gap_threshold_frac : 0.25;
    double thresh = frac * peak_env;

    /* Find longest contiguous low-envelope run (the RX dwell). */
    unsigned first_on = samples, last_on = 0;
    unsigned best_s = 0, best_len = 0, cur_s = 0, cur_len = 0;
    for (unsigned w = 0; w < nw; ++w) {
        double p = 0.0;
        for (unsigned j = 0; j < win; ++j) {
            int i, q;
            sawaiz_iq_align_decode_sample(words[w * win + j], &i, &q);
            double zi = (double)i - mi;
            double zq = (double)q - mq;
            p += zi * zi + zq * zq;
        }
        double env = sqrt(p / (double)win);
        if (env < thresh) {
            if (cur_len == 0)
                cur_s = w * win;
            cur_len += win;
        } else {
            if (first_on == samples) first_on = w*win;
            last_on = (w+1)*win;
            if (cur_s > 0 && cur_len > best_len) {
                best_s = cur_s;
                best_len = cur_len;
            }
            cur_len = 0;
        }
    }
    if (best_len == 0 || best_s == 0 || best_s + best_len >= samples)
        return SAWAIZ_TXRX_E_NO_GAP;

    unsigned guard = config->guard_samples > 0 ? config->guard_samples : 16u;
    /* Real observer bursts contain silence before and after both pulses. */
    unsigned pre_start = first_on ? first_on+guard : 0;
    unsigned post_end = last_on < nw*win ? last_on-guard : samples;
    if (best_s <= pre_start + guard + 128u || best_s + best_len + guard + 128u >= post_end)
        return SAWAIZ_TXRX_E_SHORT_SEGMENT;

    unsigned pre_len = best_s - guard - pre_start;
    unsigned post_start = best_s + best_len + guard;
    unsigned post_len = post_end - post_start;

    out->gap_start = best_s;
    out->gap_end = best_s + best_len;
    out->gap_samples = best_len;
    out->gap_duration_us = (double)best_len / config->sample_rate_hz * 1e6;
    out->pre_samples = pre_len;
    out->post_samples = post_len;

    double phi0_pre = 0.0, df_pre = 0.0, rms_pre = 0.0, snr_pre = 0.0;
    sawaiz_txrx_status_t st = fit_segment(
        words, pre_start, pre_len, config->sample_rate_hz, config->carrier_offset_hz,
        &phi0_pre, &df_pre, &rms_pre, &snr_pre);
    if (st != SAWAIZ_TXRX_OK)
        return st;

    double phi0_post = 0.0, df_post = 0.0, rms_post = 0.0, snr_post = 0.0;
    st = fit_segment(
        words, post_start, post_len, config->sample_rate_hz, config->carrier_offset_hz,
        &phi0_post, &df_post, &rms_post, &snr_post);
    if (st != SAWAIZ_TXRX_OK)
        return st;

    /* Evaluate phase jump at the midpoint of the post segment using the pre-dwell
     * slope to extrapolate across the RX dwell. */
    double t_eval = (double)(post_start + post_len / 2u) / config->sample_rate_hz;
    double phi_pre_extrap = phi0_pre + 2.0 * SAWAIZ_PI * df_pre * t_eval;
    double phi_post_meas = phi0_post + 2.0 * SAWAIZ_PI * df_post * t_eval;
    double dphi = wrap_pi(phi_post_meas - phi_pre_extrap);

    out->pre_phase_rad = wrap_pi(phi0_pre);
    out->pre_freq_hz = df_pre;
    out->pre_phase_rms_rad = rms_pre;
    out->post_phase_rad = wrap_pi(phi0_post);
    out->post_freq_hz = df_post;
    out->delta_phase_rad = dphi;
    out->delta_phase_deg = dphi * (180.0 / SAWAIZ_PI);
    out->equiv_time_ps = dphi / (2.0 * SAWAIZ_PI * config->carrier_rf_hz) * 1e12;
    out->freq_drift_hz = df_post - df_pre;
    out->pre_snr_db = snr_pre;
    out->post_snr_db = snr_post;
    return SAWAIZ_TXRX_OK;
}

static double estimate_tone_freq(
    const double *xi, const double *xq, unsigned n, double fs, double *out_snr_db)
{
    /* Coarse FFT-free beat estimation via Hann-weighted phase-difference
     * (Kay/Tretter style) + fine golden-section refinement of |DTFT(f)|. */
    double re_lag = 0.0, im_lag = 0.0;
    for (unsigned j = 1; j < n; ++j) {
        re_lag += xi[j] * xi[j - 1] + xq[j] * xq[j - 1];
        im_lag += xq[j] * xi[j - 1] - xi[j] * xq[j - 1];
    }
    double f_est = atan2(im_lag, re_lag) * fs / (2.0 * SAWAIZ_PI);

    /* Fine DFT peak search with 1/8 bin steps around f_est, then parabolic fit. */
    double bin = fs / (double)n;
    double best_f = f_est, best_p = -1.0;
    double p_vals[33];
    for (int k = -16; k <= 16; ++k) {
        double fk = f_est + (double)k * (0.125 * bin);
        double step = -2.0 * SAWAIZ_PI * fk / fs;
        double sc = cos(step), ss = sin(step);
        double wr = 1.0, wi = 0.0, pr = 0.0, pi = 0.0;
        for (unsigned j = 0; j < n; ++j) {
            pr += xi[j] * wr - xq[j] * wi;
            pi += xi[j] * wi + xq[j] * wr;
            double nr = wr * sc - wi * ss;
            double ni = wr * ss + wi * sc;
            wr = nr;
            wi = ni;
        }
        double p = pr * pr + pi * pi;
        p_vals[k + 16] = p;
        if (p > best_p) {
            best_p = p;
            best_f = fk;
        }
    }
    int best_idx = -1;
    for (int idx = 0; idx < 33; ++idx) {
        if (p_vals[idx] == best_p) {
            best_idx = idx;
            break;
        }
    }
    if (best_idx > 0 && best_idx < 32) {
        double y1 = log(p_vals[best_idx - 1] + 1e-30);
        double y2 = log(p_vals[best_idx] + 1e-30);
        double y3 = log(p_vals[best_idx + 1] + 1e-30);
        double d = (y1 - 2.0 * y2 + y3);
        if (fabs(d) > 1e-12) {
            double shift = 0.5 * (y1 - y3) / d;
            if (shift > -0.5 && shift < 0.5)
                best_f += shift * (0.125 * bin);
        }
    }
    double total = 0.0;
    for (unsigned j = 0; j < n; ++j)
        total += xi[j] * xi[j] + xq[j] * xq[j];
    total /= (double)n;
    double sig_p = best_p / ((double)n * (double)n);
    double noi_p = total - sig_p;
    if (noi_p < total * 1e-15)
        noi_p = total * 1e-15;
    double snr = 10.0 * log10(sig_p / noi_p);
    *out_snr_db = isfinite(snr) ? (snr > 300.0 ? 300.0 : snr) : 300.0;
    return best_f;
}

sawaiz_txrx_status_t sawaiz_chirp_separate_delay_cfo(
    const double *up_i, const double *up_q, unsigned n_up,
    const double *dn_i, const double *dn_q, unsigned n_dn,
    double sample_rate_hz,
    double chirp_slope_hz_per_s,
    sawaiz_chirp_timing_t *out)
{
    if (!out)
        return SAWAIZ_TXRX_E_ARG;
    memset(out, 0, sizeof(*out));
    if (!up_i || !up_q || !dn_i || !dn_q || n_up < 64u || n_dn < 64u ||
        !isfinite(sample_rate_hz) || sample_rate_hz <= 0.0 ||
        !isfinite(chirp_slope_hz_per_s) || fabs(chirp_slope_hz_per_s) <= 0.0)
        return SAWAIZ_TXRX_E_ARG;

    double snr_u = 0.0, snr_d = 0.0;
    double f_up = estimate_tone_freq(up_i, up_q, n_up, sample_rate_hz, &snr_u);
    double f_dn = estimate_tone_freq(dn_i, dn_q, n_dn, sample_rate_hz, &snr_d);

    out->f_up_hz = f_up;
    out->f_dn_hz = f_dn;
    out->up_snr_db = snr_u;
    out->dn_snr_db = snr_d;
    out->freq_offset_hz = 0.5 * (f_up + f_dn);
    out->delay_s = (f_up - f_dn) / (2.0 * chirp_slope_hz_per_s);
    out->delay_ps = out->delay_s * 1e12;
    return SAWAIZ_TXRX_OK;
}
