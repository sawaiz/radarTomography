/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Host CLI wrapper executing sawaiz_txrx_measure_jump on a raw C3 capture. */
#include "sawaiz_txrx_timing.h"

#include <errno.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv)
{
    if (argc != 5) {
        fprintf(stderr,
                "usage: %s <sample-rate-hz> <carrier-offset-hz> "
                "<carrier-rf-hz> <raw-u32-le.bin>\n",
                argv[0]);
        return 2;
    }
    double fs = strtod(argv[1], NULL);
    double f_off = strtod(argv[2], NULL);
    double f_rf = strtod(argv[3], NULL);
    FILE *fp = fopen(argv[4], "rb");
    if (!fp) {
        perror("open");
        return 2;
    }
    if (fseek(fp, 0, SEEK_END) != 0) return 2;
    long sz = ftell(fp);
    if (sz <= 0 || sz % 4) {
        fclose(fp);
        return 2;
    }
    rewind(fp);
    unsigned n = (unsigned)(sz / 4);
    uint32_t *words = malloc((size_t)sz);
    if (!words || fread(words, 1, (size_t)sz, fp) != (size_t)sz) {
        fclose(fp);
        free(words);
        return 2;
    }
    fclose(fp);

    sawaiz_txrx_config_t cfg = {
        .samples = n,
        .sample_rate_hz = fs,
        .carrier_offset_hz = f_off,
        .carrier_rf_hz = f_rf,
        .gap_threshold_frac = 0.25,
        .guard_samples = 16u,
    };
    sawaiz_txrx_result_t r;
    sawaiz_txrx_status_t st = sawaiz_txrx_measure_jump(words, n, &cfg, &r);
    printf("{\"status\":\"%s\",\"ok\":%s,\"gap_start\":%u,\"gap_end\":%u,"
           "\"gap_duration_us\":%.6f,\"pre_samples\":%u,\"post_samples\":%u,"
           "\"pre_freq_hz\":%.9f,\"post_freq_hz\":%.9f,"
           "\"delta_phase_rad\":%.12g,\"delta_phase_deg\":%.9f,"
           "\"equiv_time_ps\":%.9f,\"freq_drift_hz\":%.9f,"
           "\"pre_snr_db\":%.6f,\"post_snr_db\":%.6f,"
           "\"clipped\":%s,\"gain_changed\":%s}\n",
           sawaiz_txrx_status_name(st),
           st == SAWAIZ_TXRX_OK ? "true" : "false",
           r.gap_start, r.gap_end, r.gap_duration_us,
           r.pre_samples, r.post_samples,
           r.pre_freq_hz, r.post_freq_hz,
           r.delta_phase_rad, r.delta_phase_deg,
           r.equiv_time_ps, r.freq_drift_hz,
           r.pre_snr_db, r.post_snr_db,
           r.clipped ? "true" : "false",
           r.gain_changed ? "true" : "false");
    free(words);
    return st == SAWAIZ_TXRX_OK ? 0 : 1;
}
