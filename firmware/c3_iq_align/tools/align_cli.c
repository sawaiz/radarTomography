/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Host sidecar for the simulation and archived C3 captures. */
#include "sawaiz_iq_align.h"

#include <errno.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv)
{
    if (argc != 5) {
        fprintf(stderr,
                "usage: %s <sample-rate-hz> <pilot-offset-hz> "
                "<pilot-rf-hz> <raw-u32-le.bin>\n",
                argv[0]);
        return 2;
    }
    char *end = NULL;
    errno = 0;
    double fs = strtod(argv[1], &end);
    if (!end || *end || errno) return 2;
    end = NULL;
    double pilot = strtod(argv[2], &end);
    if (!end || *end) return 2;
    end = NULL;
    double rf = strtod(argv[3], &end);
    if (!end || *end) return 2;
    FILE *file = fopen(argv[4], "rb");
    if (!file) {
        perror("open");
        return 2;
    }
    if (fseek(file, 0, SEEK_END) != 0) return 2;
    long size = ftell(file);
    if (size <= 0 || size % 4 || size / 4 > SAWAIZ_IQ_ALIGN_MAX_SAMPLES) {
        fclose(file);
        fprintf(stderr, "invalid capture length\n");
        return 2;
    }
    rewind(file);
    unsigned n = (unsigned)(size / 4);
    uint32_t *words = malloc((size_t)size);
    if (!words || fread(words, 1, (size_t)size, file) != (size_t)size) {
        fclose(file);
        free(words);
        fprintf(stderr, "short read\n");
        return 2;
    }
    fclose(file);

    sawaiz_iq_align_config_t cfg = {
        .samples = n,
        .sample_rate_hz = fs,
        .pilot_offset_hz = pilot,
        .pilot_rf_hz = rf,
    };
    sawaiz_iq_align_result_t result;
    sawaiz_iq_align_status_t status =
        sawaiz_iq_align_estimate(words, n, &cfg, &result);
    printf("{\"status\":\"%s\",\"ok\":%s,\"samples\":%u,"
           "\"blocks\":%u,\"block_length\":%u,"
           "\"phase_rad\":%.12g,\"freq_offset_hz\":%.12g,"
           "\"phase_rms_rad\":%.12g,\"freq_stderr_hz\":%.12g,"
           "\"snr_db\":%.12g,\"clock_scale_ppm\":%.12g,"
           "\"max_step_rad\":%.12g,\"gain_changes\":%u,"
           "\"clipped_samples\":%u,\"gain_index\":%u,"
           "\"alias_suspect\":%s,\"gain_changed\":%s,\"clipped\":%s}\n",
           sawaiz_iq_align_status_name(status),
           status == SAWAIZ_IQ_ALIGN_OK ? "true" : "false",
           result.samples, result.blocks, result.block_length,
           result.phase_rad, result.freq_offset_hz, result.phase_rms_rad,
           result.freq_stderr_hz, result.snr_db, result.clock_scale_ppm,
           result.max_step_rad, result.gain_changes,
           result.clipped_samples, result.gain_index,
           result.alias_suspect ? "true" : "false",
           result.gain_changed ? "true" : "false",
           result.clipped ? "true" : "false");
    free(words);
    return status == SAWAIZ_IQ_ALIGN_OK ? 0 : 1;
}
