/* SPDX-License-Identifier: GPL-3.0-or-later
 * C3 only. GPIO4 on TX drives all observer inputs. Dedicated test fixture.
 * Timestamp polling latency is included. No cycle-accurate trigger claim.
 */
#pragma once
#include "driver/gpio.h"
#include "esp_rom_sys.h"
#include "esp_mac.h"
#define FIXTURE_PIN GPIO_NUM_4

static bool sawaiz_identity(const char *line) {
    if (strcmp(line, "BENCH?")) return false;
    uint8_t mac[6];
    if (esp_efuse_mac_get_default(mac) != ESP_OK) {
        reply("ERR identity\n");
        return true;
    }
    char buf[64];
#ifdef SAWAIZ_FIXTURE_TX
    const char *role = "FIXTURE_TX";
#else
    const char *role = "RX";
#endif
    snprintf(buf, sizeof(buf), "BENCH 1 C3 %s " MACSTR "\n", role, MAC2STR(mac));
    reply(buf);
    return true;
}

#if defined(SAWAIZ_FIXTURE_TX)
#if !CONFIG_ESP_PHY_ENABLE_CERT_TEST
#error "Enable CONFIG_ESP_PHY_ENABLE_CERT_TEST on the dedicated fixture transmitter"
#endif
#include "esp_phy_cert_test.h"
static unsigned channel, dwell_n, dwell_elapsed;
static bool sawaiz_trigger(unsigned lead, unsigned mhz) {
    channel = 1+(mhz-2412)/5;
    frequency_mhz = mhz;
    rx_ready = false;
    prepare_rx();
    gpio_config_t cfg = {.pin_bit_mask=1ULL<<FIXTURE_PIN, .mode=GPIO_MODE_OUTPUT};
    if (!gain_applied || gpio_set_level(FIXTURE_PIN, 0) || gpio_config(&cfg)) return false;
    if (gpio_set_level(FIXTURE_PIN, 1)) return false;
    esp_rom_delay_us(lead);
    return gpio_set_level(FIXTURE_PIN, 0)==ESP_OK;
}
static bool sawaiz_phy_tx_tone_start(unsigned mhz, unsigned backoff) {
    if (frequency_mhz != mhz) return false;
    rx_ready = false;
    esp_phy_test_start_stop(3);
    esp_phy_wifi_tx_tone(1, channel, backoff);
    return true; /* API is void. Check both pulses on observers. */
}
static void sawaiz_phy_tx_tone_stop(void) {
    esp_phy_wifi_tx_tone(0, channel, 0);
    esp_phy_test_start_stop(0);
}
static void sawaiz_delay_us(unsigned t) { esp_rom_delay_us(t); }
static bool sawaiz_rx_dwell(unsigned us) {
    /* The normal 3 ms retune delay exceeds a full 16 MS/s observer record.
     * Re-enter RX on the already calibrated channel. Verify settling on the
     * fixture using the saved dwell IQ before interpreting phase. */
    prepare_rx_settle(100);
    dwell_n = us*16;
    burst_phase_disarm();
    return dwell_n<=IQ_WORDS && acquire_iq(dwell_n,6,&dwell_elapsed);
}
static void sawaiz_send_dwell(void) {
    burst_send_capture(dwell_n,0,dwell_elapsed);
}
#include "sawaiz_tx_bench_command.h"
#else
static bool waiting_for_edge;
static int64_t edge;
static bool wait_fixture(void) {
    if (!waiting_for_edge) return true;
    waiting_for_edge = false;
    if (gpio_get_level(FIXTURE_PIN)) { reply("ERR stale_trigger\n"); return false; }
    reply("ARMED\n");
    int64_t limit=esp_timer_get_time()+4500000;
    while (!gpio_get_level(FIXTURE_PIN)) {
        if (esp_timer_get_time()>=limit) { reply("ERR trigger_timeout\n"); return false; }
    }
    edge=esp_timer_get_time();
    return true;
}
static bool sawaiz_arm(const char *line) {
    if (strncmp(line,"ARMCAP ",7)) return false;
    unsigned n, rate, elapsed;
    static unsigned seq;
    char extra, header[96];
    if (sscanf(line,"ARMCAP %u %u %c",&n,&rate,&extra)!=2 ||
        n<256 || n>IQ_WORDS || (rate!=6 && rate!=1 && rate!=0)) {
        reply("ERR arm_args\n"); return true;
    }
    prepare_rx();
    burst_phase_disarm();
    gpio_config_t cfg = {.pin_bit_mask=1ULL<<FIXTURE_PIN,.mode=GPIO_MODE_INPUT,
                         .pull_down_en=GPIO_PULLDOWN_ENABLE};
    if (!gain_applied || gain_mode!=GAIN_MANUAL || gpio_config(&cfg) ||
        gpio_get_level(FIXTURE_PIN)) { reply("ERR arm_setup\n"); return true; }
    waiting_for_edge=true;
    bool ok=acquire_iq(n,rate,&elapsed);
    waiting_for_edge=false;
    if (!ok) return true;
    snprintf(header,sizeof(header),"TRIGGER %u %" PRId64 " %" PRId64 "\n",
             ++seq,edge,sawaiz_capture_start_us);
    reply(header);
    burst_send_capture(n,0,elapsed);
    return true;
}
#endif
