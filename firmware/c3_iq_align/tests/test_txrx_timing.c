/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "sawaiz_txrx_timing.h"

#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define PI 3.14159265358979323846264338327950288

/* Minimal mock environment for sawaiz_tx_bench_command.h */
static char last_reply[256];
static int tx_starts = 0, tx_stops = 0;
static unsigned last_freq = 0, last_backoff = 0;
static unsigned long total_delay_us = 0;
static void reply(const char *s) { strncpy(last_reply, s, sizeof(last_reply) - 1); last_reply[sizeof(last_reply) - 1] = 0; }
static bool sawaiz_phy_tx_tone_start(unsigned f, unsigned b) { ++tx_starts; last_freq = f; last_backoff = b; return true; }
static void sawaiz_phy_tx_tone_stop(void) { ++tx_stops; }
static void sawaiz_delay_us(unsigned us) { total_delay_us += us; }
static bool sawaiz_trigger(unsigned lead, unsigned f) {return lead==100 && f==2412;}
static bool sawaiz_rx_dwell(unsigned us) {assert(tx_stops==1); total_delay_us+=us;return true;}
static void sawaiz_send_dwell(void) {assert(tx_stops==2);}
#include "sawaiz_tx_bench_command.h"

static uint32_t rng_s = 0x12345678u;
static double rand_norm(void)
{
    rng_s ^= rng_s << 13; rng_s ^= rng_s >> 17; rng_s ^= rng_s << 5;
    double u1 = ((rng_s & 0xffffffu) + 1.0) / 16777217.0;
    rng_s ^= rng_s << 13; rng_s ^= rng_s >> 17; rng_s ^= rng_s << 5;
    double u2 = ((rng_s & 0xffffffu) + 1.0) / 16777217.0;
    return sqrt(-2.0 * log(u1)) * cos(2.0 * PI * u2);
}

static uint32_t enc(double i, double q, unsigned g)
{
    int ii = (int)llround(i);
    int qq = (int)llround(q);
    if (ii > 511) ii = 511;
    if (ii < -512) ii = -512;
    if (qq > 511) qq = 511;
    if (qq < -512) qq = -512;
    return ((unsigned)ii & 0x3ffu) | (((unsigned)(-qq) & 0x3ffu) << 10) | ((g & 0xffu) << 20);
}

static double wrap_deg(double d)
{
    d = fmod(d + 180.0, 360.0);
    if (d < 0.0) d += 360.0;
    return d - 180.0;
}

static void check_jump(double fs, double jump_deg, double df_hz, double dwell_us)
{
    const unsigned n = 16380u;
    uint32_t *w = calloc(n, sizeof(*w));
    assert(w);
    const double f_nom = 1.25e6;
    const double f_rf = 2.41325e9;
    const double jump_rad = jump_deg * PI / 180.0;
    const unsigned g_len = (unsigned)llround(dwell_us * 1e-6 * fs);
    const unsigned g_start = (n - g_len) / 2u;
    const unsigned g_end = g_start + g_len;
    for (unsigned j = 0; j < n; ++j) {
        double t = (double)j / fs;
        double i = 1.8 * rand_norm();
        double q = 1.8 * rand_norm();
        if (j < g_start || j >= g_end) {
            double ph = 2.0 * PI * (f_nom + df_hz) * t + 0.35;
            if (j >= g_end)
                ph += jump_rad;
            i += 180.0 * cos(ph);
            q += 180.0 * sin(ph);
        }
        w[j] = enc(i, q, 41u);
    }
    sawaiz_txrx_config_t cfg = {
        .samples = n,
        .sample_rate_hz = fs,
        .carrier_offset_hz = f_nom,
        .carrier_rf_hz = f_rf,
    };
    sawaiz_txrx_result_t r;
    sawaiz_txrx_status_t st = sawaiz_txrx_measure_jump(w, n, &cfg, &r);
    assert(st == SAWAIZ_TXRX_OK);
    double err = fabs(wrap_deg(r.delta_phase_deg - jump_deg));
    assert(err < 1.0);
    assert(fabs(r.pre_freq_hz - df_hz) < 15.0);
    double period_ps = 1e12 / f_rf;
    double expected_ps = wrap_deg(jump_deg) * (PI / 180.0) / (2.0 * PI * f_rf) * 1e12;
    double dt_err = fmod(r.equiv_time_ps - expected_ps + 0.5 * period_ps, period_ps);
    if (dt_err < 0.0) dt_err += period_ps;
    dt_err -= 0.5 * period_ps;
    assert(fabs(dt_err) < 1.5);
    /* A triggered observer sees quiet margins on both ends. */
    for (unsigned j=0; j<1536; j++) {
        w[j]=enc(0,0,41u);
        w[n-1-j]=enc(0,0,41u);
    }
    assert(sawaiz_txrx_measure_jump(w,n,&cfg,&r)==SAWAIZ_TXRX_OK);
    assert(fabs(wrap_deg(r.delta_phase_deg-jump_deg))<2.0);
    free(w);
}

static void check_chirp(void)
{
    const unsigned n = 4000u;
    const double fs = 40e6;
    const double bw = 20e6;
    const double dur = (double)n / fs; /* 100 us */
    const double slope = bw / dur;     /* 2e11 Hz/s */
    const double cfo_hz = 12345.0;
    const double delay_s = 8.45e-9;    /* 8,450 ps */

    double *ui = calloc(n, sizeof(double)), *uq = calloc(n, sizeof(double));
    double *di = calloc(n, sizeof(double)), *dq = calloc(n, sizeof(double));
    assert(ui && uq && di && dq);
    for (unsigned j = 0; j < n; ++j) {
        double t = (double)j / fs;
        double f_up = cfo_hz + slope * delay_s;
        double f_dn = cfo_hz - slope * delay_s;
        ui[j] = 100.0 * cos(2.0 * PI * f_up * t + 0.3) + 0.5 * rand_norm();
        uq[j] = 100.0 * sin(2.0 * PI * f_up * t + 0.3) + 0.5 * rand_norm();
        di[j] = 100.0 * cos(2.0 * PI * f_dn * t - 0.8) + 0.5 * rand_norm();
        dq[j] = 100.0 * sin(2.0 * PI * f_dn * t - 0.8) + 0.5 * rand_norm();
    }
    sawaiz_chirp_timing_t res;
    assert(sawaiz_chirp_separate_delay_cfo(ui, uq, n, di, dq, n, fs, slope, &res) == SAWAIZ_TXRX_OK);
    assert(fabs(res.freq_offset_hz - cfo_hz) < 10.0);
    assert(fabs(res.delay_ps - delay_s * 1e12) < 50.0);
    free(ui); free(uq); free(di); free(dq);
}

static void check_tx_cmd_guards(void)
{
    assert(sawaiz_tx_bench_command("TXRX?"));
    assert(strstr(last_reply, "FIXTURE") != NULL);
    assert(sawaiz_tx_bench_command("TXRX 2412 100 100 100 120"));
    assert(strstr(last_reply, "ERR") != NULL);
    assert(sawaiz_tx_bench_command("TXRX 2412 100 100 100 120 BAD 100"));
    assert(strstr(last_reply, "ERR txrx_fixture_token_required") != NULL);
    assert(sawaiz_tx_bench_command("TXRX 2500 100 100 100 120 FIXTURE 100"));
    assert(strstr(last_reply, "ERR txrx_freq") != NULL);
    assert(tx_starts == 0 && tx_stops == 0);

    assert(sawaiz_tx_bench_command("TXRX 2412 80 100 80 120 FIXTURE 100"));
    assert(strstr(last_reply, "TXRX OK 2412 80 100 80 120") != NULL);
    assert(tx_starts == 2 && tx_stops == 2 && total_delay_us == 260 && last_freq == 2412 && last_backoff == 120);
}

int main(void)
{
    check_jump(80e6, 0.0, -25000.0, 50.0);
    check_jump(80e6, 37.0, 18000.0, 50.0);
    check_jump(40e6, 180.0, -40000.0, 100.0);
    check_jump(40e6, -90.0, 32000.0, 100.0);
    check_jump(16e6, 37.0, 15000.0, 250.0);
    check_chirp();
    check_tx_cmd_guards();
    puts("PASS: TX->RX->TX jump detection (80/40/16 MS/s), chirp delay/CFO separation, and TXRX safety guards");
    return 0;
}
