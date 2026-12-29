/* SPDX-License-Identifier: GPL-3.0-or-later */
/*
 * Optional ESP-SDR ESP32-C3 diagnostic command.
 *
 * Include after IQ_BUFFER, reply(), acquire_iq(), burst_phase_* and the gain
 * state are defined, and after sawaiz_iq_align.h has been included. The
 * receiver defines sawaiz_capture_start_us immediately before the trigger.
 */
#pragma once

#include <inttypes.h>
#include <math.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

#include "sawaiz_iq_align.h"

static double sawaiz_iqalign_rate_hz(unsigned rate)
{
    switch (rate) {
    case 0:
        return 80e6;
    case 1:
        return 40e6;
#if CONFIG_IDF_TARGET_ESP32C5
    case 2: return 20e6;
    case 3: return 10e6;
    case 4: return 8e6;
    case 5: return 4e6;
#else
    case 6:
        return 16e6;
#endif
    default:
        return 0.0;
    }
}

static bool sawaiz_iqalign_command(const char *line)
{
    if (!strcmp(line, "IQALIGN?")) {
        reply("IQALIGN <samples> <rate> <pilot_offset_hz> <pilot_rf_hz>; "
              "raw words follow\n");
        return true;
    }
    if (strncmp(line, "IQALIGN ", 8))
        return false;

    unsigned n = 0, rate = 0;
    long long pilot_hz = 0, pilot_rf_hz = 0;
    char extra;
    if (sscanf(line, "IQALIGN %u %u %lld %lld %c", &n, &rate, &pilot_hz,
               &pilot_rf_hz, &extra) != 4) {
        reply("ERR iqalign_args\n");
        return true;
    }
    if (n < SAWAIZ_IQ_ALIGN_MIN_SAMPLES || n > IQ_WORDS) {
        reply("ERR iqalign_samples\n");
        return true;
    }
    double fs = sawaiz_iqalign_rate_hz(rate);
    if (fs <= 0.0) {
        reply("ERR iqalign_rate\n");
        return true;
    }
    double pilot = (double)pilot_hz;
    if (fabs(pilot) < SAWAIZ_IQ_ALIGN_MIN_ABS_PILOT_HZ ||
        fabs(pilot) > SAWAIZ_IQ_ALIGN_MAX_ABS_PILOT_HZ ||
        fabs(pilot) > 0.45 * fs) {
        reply("ERR iqalign_pilot\n");
        return true;
    }
    if (pilot_rf_hz <= 0 || pilot_rf_hz > 7000000000ll ||
        pilot_rf_hz <= (long long)fabs(pilot)) {
        reply("ERR iqalign_rf\n");
        return true;
    }
    if (gain_mode != GAIN_MANUAL
#if !CONFIG_IDF_TARGET_ESP32C5
        || !gain_applied
#endif
    ) {
        reply("ERR iqalign_manual_gain\n");
        return true;
    }

    unsigned elapsed_us = 0;
    burst_phase_arm();
    bool ok = acquire_iq(n, rate, &elapsed_us);
    burst_phase_disarm();
    if (!ok)
        return true;
    sawaiz_iq_align_config_t config = {
        .samples = n,
        .sample_rate_hz = fs,
        .pilot_offset_hz = pilot,
        .pilot_rf_hz = (double)pilot_rf_hz,
    };
    sawaiz_iq_align_result_t result;
    sawaiz_iq_align_status_t status =
        sawaiz_iq_align_estimate(IQ_BUFFER, n, &config, &result);
    if (status != SAWAIZ_IQ_ALIGN_OK || result.clipped) {
        char error[64];
        snprintf(error, sizeof(error), "ERR iqalign_%s%s\n",
                 sawaiz_iq_align_status_name(status),
                 status == SAWAIZ_IQ_ALIGN_OK ? "_clipped" : "");
        reply(error);
        return true;
    }

    uint32_t crc = esp_rom_crc32_le(0, (const uint8_t *)IQ_BUFFER,
                                   (size_t)n * sizeof(uint32_t));
    char header[320];
    snprintf(header, sizeof(header),
             "IQALIGN %u %u %.9f %.9f %.9f %.9f %.6f %.9f %" PRIi64
             " %u %08" PRIx32 "\n",
             n, rate, result.phase_rad, result.freq_offset_hz,
             result.phase_rms_rad, result.freq_stderr_hz, result.snr_db,
             result.clock_scale_ppm, sawaiz_capture_start_us, elapsed_us,
             crc);
    if (!send_bytes(header, strlen(header)))
        return true;
    (void)send_bytes((const void *)IQ_BUFFER,
                     (size_t)n * sizeof(uint32_t));
    return true;
}
