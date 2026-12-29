/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "sawaiz_iq_align.h"

#include <math.h>
#include <string.h>

#define SAWAIZ_PI 3.14159265358979323846264338327950288
#define SAWAIZ_MAX_BLOCKS 256u

static int sign_extend_10(unsigned value)
{
    value &= 0x3ffu;
    return (value & 0x200u) ? (int)value - 1024 : (int)value;
}

void sawaiz_iq_align_decode_sample(uint32_t word, int *i, int *q)
{
    if (!i || !q)
        return;
    *i = sign_extend_10(word);
    *q = -sign_extend_10(word >> 10);
}

const char *sawaiz_iq_align_status_name(sawaiz_iq_align_status_t status)
{
    switch (status) {
    case SAWAIZ_IQ_ALIGN_OK:
        return "ok";
    case SAWAIZ_IQ_ALIGN_E_ARG:
        return "arg";
    case SAWAIZ_IQ_ALIGN_E_SAMPLES:
        return "samples";
    case SAWAIZ_IQ_ALIGN_E_PILOT:
        return "pilot";
    case SAWAIZ_IQ_ALIGN_E_GAIN_CHANGED:
        return "gain_changed";
    case SAWAIZ_IQ_ALIGN_E_NO_CARRIER:
        return "no_carrier";
    case SAWAIZ_IQ_ALIGN_E_WEAK:
        return "weak";
    case SAWAIZ_IQ_ALIGN_E_ALIAS:
        return "alias";
    }
    return "unknown";
}

double sawaiz_iq_align_clock_ppm(double freq_offset_hz, double pilot_rf_hz)
{
    if (!isfinite(freq_offset_hz) || !isfinite(pilot_rf_hz) ||
        pilot_rf_hz <= 0.0 || pilot_rf_hz + freq_offset_hz <= 0.0)
        return NAN;
    return 1e6 * (-freq_offset_hz / (pilot_rf_hz + freq_offset_hz));
}

static double wrap_pi(double angle)
{
    if (!isfinite(angle))
        return angle;
    angle = fmod(angle + SAWAIZ_PI, 2.0 * SAWAIZ_PI);
    if (angle < 0.0)
        angle += 2.0 * SAWAIZ_PI;
    return angle - SAWAIZ_PI;
}

static int configured_block_length(unsigned samples, double fs)
{
    /* About 4 us keeps a +/-100 kHz residual comfortably inside the
     * adjacent-block unwrap range. At least 16 blocks are retained. */
    double wanted = fs * 4e-6;
    unsigned block = wanted > 1.0 ? (unsigned)(wanted + 0.5) : 1u;
    unsigned by_count = samples / 16u;
    if (block > by_count)
        block = by_count;
    if (block < 32u)
        block = 32u;
    if (block > samples / 8u)
        block = samples / 8u;
    return (int)block;
}

sawaiz_iq_align_status_t sawaiz_iq_align_estimate(
    const uint32_t *words,
    unsigned samples,
    const sawaiz_iq_align_config_t *config,
    sawaiz_iq_align_result_t *out)
{
    if (!out)
        return SAWAIZ_IQ_ALIGN_E_ARG;
    memset(out, 0, sizeof(*out));
    out->clock_scale_ppm = NAN;
    out->gain_index = 0xffffffffu;
    if (!words || !config || !isfinite(config->sample_rate_hz) ||
        config->sample_rate_hz <= 0.0 || !isfinite(config->pilot_offset_hz) ||
        !isfinite(config->pilot_rf_hz) || config->pilot_rf_hz < 0.0)
        return SAWAIZ_IQ_ALIGN_E_ARG;
    if (samples < SAWAIZ_IQ_ALIGN_MIN_SAMPLES ||
        samples > SAWAIZ_IQ_ALIGN_MAX_SAMPLES)
        return SAWAIZ_IQ_ALIGN_E_SAMPLES;
    double abs_pilot = fabs(config->pilot_offset_hz);
    if (abs_pilot < SAWAIZ_IQ_ALIGN_MIN_ABS_PILOT_HZ ||
        abs_pilot > SAWAIZ_IQ_ALIGN_MAX_ABS_PILOT_HZ ||
        abs_pilot > 0.45 * config->sample_rate_hz)
        return SAWAIZ_IQ_ALIGN_E_PILOT;
    if (config->pilot_rf_hz > 0.0 && config->pilot_rf_hz <= abs_pilot)
        return SAWAIZ_IQ_ALIGN_E_PILOT;

    out->samples = samples;
    out->block_length = (unsigned)configured_block_length(
        samples, config->sample_rate_hz);
    if (out->block_length < 16u) {
        memset(out, 0, sizeof(*out));
        return SAWAIZ_IQ_ALIGN_E_ARG;
    }
    out->blocks = samples / out->block_length;
    if (out->blocks < 8u || out->blocks > SAWAIZ_MAX_BLOCKS) {
        memset(out, 0, sizeof(*out));
        return SAWAIZ_IQ_ALIGN_E_SAMPLES;
    }

    const unsigned b = out->block_length;
    const double fs = config->sample_rate_hz;
    const double pilot = config->pilot_offset_hz;
    const double step = -2.0 * SAWAIZ_PI * pilot / fs;
    const double step_cos = cos(step);
    const double step_sin = sin(step);
    double phase[SAWAIZ_MAX_BLOCKS];
    double total_power = 0.0;
    unsigned gain_changes = 0;
    unsigned clipped_samples = 0;
    unsigned gain_index = (words[0] >> 20) & 0xffu;
    double global_i = 0.0, global_q = 0.0;

    for (unsigned j = 0; j < samples; ++j) {
        unsigned gain = (words[j] >> 20) & 0xffu;
        if (gain != gain_index)
            ++gain_changes;
        int i, q;
        sawaiz_iq_align_decode_sample(words[j], &i, &q);
        global_i += i;
        global_q += q;
        if (i <= -512 || i >= 511 || q <= -512 || q >= 511)
            ++clipped_samples;
    }
    out->gain_index = gain_index;
    out->gain_changes = gain_changes;
    out->gain_changed = gain_changes != 0;
    out->clipped_samples = clipped_samples;
    out->clipped = clipped_samples != 0;
    if (gain_changes)
        return SAWAIZ_IQ_ALIGN_E_GAIN_CHANGED;
    const double mean_i = global_i / (double)samples;
    const double mean_q = global_q / (double)samples;

    for (unsigned m = 0; m < out->blocks; ++m) {
        const unsigned start = m * b;
        const long double theta =
            -2.0L * (long double)SAWAIZ_PI * (long double)pilot *
            (long double)start / (long double)fs;
        double wr = cos((double)theta);
        double wi = sin((double)theta);
        double cr = 0.0, ci = 0.0;
        for (unsigned j = 0; j < b; ++j) {
            int i, q;
            sawaiz_iq_align_decode_sample(words[start + j], &i, &q);
            const double zi = (double)i - mean_i;
            const double zq = (double)q - mean_q;
            total_power += zi * zi + zq * zq;
            cr += zi * wr - zq * wi;
            ci += zi * wi + zq * wr;
            const double next_r = wr * step_cos - wi * step_sin;
            const double next_i = wr * step_sin + wi * step_cos;
            wr = next_r;
            wi = next_i;
        }
        phase[m] = atan2(ci, cr);
        const double magnitude = hypot(cr, ci);
        if (!isfinite(phase[m]) || !isfinite(magnitude)) {
            memset(out, 0, sizeof(*out));
            return SAWAIZ_IQ_ALIGN_E_NO_CARRIER;
        }
    }
    total_power /= (double)(b * out->blocks);

    double max_step = 0.0;
    for (unsigned m = 1; m < out->blocks; ++m) {
        double delta = wrap_pi(phase[m] - phase[m - 1]);
        if (fabs(delta) > max_step)
            max_step = fabs(delta);
        phase[m] = phase[m - 1] + delta;
    }
    out->max_step_rad = max_step;
    out->alias_suspect = max_step > 0.75 * SAWAIZ_PI;
    if (out->alias_suspect)
        return SAWAIZ_IQ_ALIGN_E_ALIAS;

    double sx = 0.0, sy = 0.0, sxx = 0.0, sxy = 0.0;
    for (unsigned m = 0; m < out->blocks; ++m) {
        double t = ((double)m * b + 0.5 * ((double)b - 1.0)) / fs;
        sx += t;
        sy += phase[m];
        sxx += t * t;
        sxy += t * phase[m];
    }
    const double n = (double)out->blocks;
    const double denom = n * sxx - sx * sx;
    if (!(denom > 0.0) || !isfinite(denom)) {
        memset(out, 0, sizeof(*out));
        return SAWAIZ_IQ_ALIGN_E_NO_CARRIER;
    }
    const double slope = (n * sxy - sx * sy) / denom;
    const double intercept = (sy - slope * sx) / n;
    double rss = 0.0;
    for (unsigned m = 0; m < out->blocks; ++m) {
        double t = ((double)m * b + 0.5 * ((double)b - 1.0)) / fs;
        double residual = phase[m] - (intercept + slope * t);
        rss += residual * residual;
    }
    const double residual_variance =
        out->blocks > 2 ? rss / (double)(out->blocks - 2) : 0.0;
    const double t_center = sx / n;
    double tss = 0.0;
    for (unsigned m = 0; m < out->blocks; ++m) {
        double t = ((double)m * b + 0.5 * ((double)b - 1.0)) / fs;
        double d = t - t_center;
        tss += d * d;
    }
    out->phase_rad = wrap_pi(intercept);
    out->freq_offset_hz = slope / (2.0 * SAWAIZ_PI);
    out->phase_rms_rad = sqrt(rss / n);
    out->freq_stderr_hz =
        tss > 0.0 ? sqrt(residual_variance / tss) / (2.0 * SAWAIZ_PI) : 0.0;
    out->clock_scale_ppm =
        config->pilot_rf_hz > 0.0
            ? sawaiz_iq_align_clock_ppm(out->freq_offset_hz,
                                       config->pilot_rf_hz)
            : NAN;

    /* Recompute coherent pilot amplitude at the fitted frequency (pilot + df)
     * so sinc roll-off across a 4 us block does not leak pilot power into the
     * noise estimate and falsely depress snr_db for larger crystal offsets. */
    const double fit_step =
        -2.0 * SAWAIZ_PI * (pilot + out->freq_offset_hz) / fs;
    const double fcos = cos(fit_step);
    const double fsin = sin(fit_step);
    double wr = 1.0, wi = 0.0;
    double pr = 0.0, pi = 0.0;
    const unsigned used_samples = b * out->blocks;
    for (unsigned j = 0; j < used_samples; ++j) {
        int i, q;
        sawaiz_iq_align_decode_sample(words[j], &i, &q);
        const double zi = (double)i - mean_i;
        const double zq = (double)q - mean_q;
        pr += zi * wr - zq * wi;
        pi += zi * wi + zq * wr;
        const double next_r = wr * fcos - wi * fsin;
        const double next_i = wr * fsin + wi * fcos;
        wr = next_r;
        wi = next_i;
    }
    const double corr_mag = hypot(pr, pi);
    const double amplitude = corr_mag / (double)used_samples;
    const double signal_power = amplitude * amplitude;
    double noise_power = total_power - signal_power;
    if (!isfinite(corr_mag) || !(amplitude > 0.0) ||
        !isfinite(total_power)) {
        memset(out, 0, sizeof(*out));
        return SAWAIZ_IQ_ALIGN_E_NO_CARRIER;
    }
    if (noise_power < total_power * 1e-15)
        noise_power = total_power * 1e-15;
    const double snr_db = 10.0 * log10(signal_power / noise_power);
    out->snr_db = isfinite(snr_db) ? (snr_db > 300.0 ? 300.0 : snr_db)
                                   : 300.0;
    if (out->snr_db < 0.0)
        return SAWAIZ_IQ_ALIGN_E_WEAK;
    return SAWAIZ_IQ_ALIGN_OK;
}
