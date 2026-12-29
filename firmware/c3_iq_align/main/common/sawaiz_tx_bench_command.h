/* SPDX-License-Identifier: GPL-3.0-or-later */
/*
 * Optional guarded CW transmit / TX->RX->TX bench command (OFF by default).
 *
 * Enable only on a terminated, shielded fixture with attenuation and isolation.
 * Requires the literal token `FIXTURE` to prevent accidental radiation.
 *
 * Include after reply(), sawaiz_phy_tx_tone_start(freq_mhz, backoff_qdb),
 * sawaiz_phy_tx_tone_stop(), and sawaiz_delay_us(us) are supplied by the
 * target ESP-IDF build or host test harness.
 */
#pragma once

#include <stdbool.h>
#include <stdio.h>
#include <string.h>

#define SAWAIZ_TX_MIN_MHZ 2400u
#define SAWAIZ_TX_MAX_MHZ 2484u
#define SAWAIZ_TX_MIN_DWELL_US 10u
#define SAWAIZ_TX_MAX_DWELL_US 100000u
#define SAWAIZ_TX_MIN_PULSE_US 10u
#define SAWAIZ_TX_MAX_PULSE_US 100000u

static bool sawaiz_tx_bench_command(const char *line)
{
    if (!strcmp(line, "TXRX?")) {
        reply("TXRX <freq_mhz> <pre_us> <dwell_us> <post_us> <backoff_qdb> FIXTURE <lead_us>\n");
        return true;
    }
    if (strncmp(line, "TXRX ", 5))
        return false;

    unsigned freq_mhz = 0, pre_us = 0, dwell_us = 0, post_us = 0, backoff = 0;
    unsigned lead = 0;
    char token[16] = {0};
    char extra;
    if (sscanf(line, "TXRX %u %u %u %u %u %15s %u %c",
               &freq_mhz, &pre_us, &dwell_us, &post_us, &backoff, token, &lead, &extra) != 7) {
        reply("ERR txrx_args\n");
        return true;
    }
    if (strcmp(token, "FIXTURE") != 0) {
        reply("ERR txrx_fixture_token_required\n");
        return true;
    }
    if (freq_mhz < 2412 || freq_mhz > 2472 || (freq_mhz-2412)%5) {
        reply("ERR txrx_freq\n");
        return true;
    }
    if (pre_us < SAWAIZ_TX_MIN_PULSE_US || pre_us > SAWAIZ_TX_MAX_PULSE_US ||
        post_us < SAWAIZ_TX_MIN_PULSE_US || post_us > SAWAIZ_TX_MAX_PULSE_US) {
        reply("ERR txrx_pulse\n");
        return true;
    }
    if (dwell_us < SAWAIZ_TX_MIN_DWELL_US || dwell_us > SAWAIZ_TX_MAX_DWELL_US) {
        reply("ERR txrx_dwell\n");
        return true;
    }
    if (lead < 50 || lead > 500 || dwell_us < 16 || dwell_us > 1000 || pre_us > 500 || post_us > 500) {
        reply("ERR txrx_window\n");
        return true;
    }
    if (backoff < 40u || backoff > 200u) {
        reply("ERR txrx_backoff\n");
        return true;
    }

    if (!sawaiz_trigger(lead, freq_mhz)) { reply("ERR trigger\n"); return true; }
    if (!sawaiz_phy_tx_tone_start(freq_mhz, backoff)) {
        reply("ERR txrx_start\n");
        return true;
    }
    sawaiz_delay_us(pre_us);
    sawaiz_phy_tx_tone_stop();
    if (!sawaiz_rx_dwell(dwell_us)) {
        reply("ERR rx_dwell\n");
        return true;
    }
    if (!sawaiz_phy_tx_tone_start(freq_mhz, backoff)) {
        reply("ERR txrx_restart\n");
        return true;
    }
    sawaiz_delay_us(post_us);
    sawaiz_phy_tx_tone_stop();

    char resp[128];
    snprintf(resp, sizeof(resp), "TXRX OK %u %u %u %u %u\n",
             freq_mhz, pre_us, dwell_us, post_us, backoff);
    reply(resp);
    sawaiz_send_dwell();
    return true;
}
