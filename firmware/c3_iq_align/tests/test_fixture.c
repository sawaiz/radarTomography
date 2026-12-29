/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Exercise the real C3 command bindings with a virtual clock and GPIO. */
#include <assert.h>
#include <inttypes.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#define ESP_OK 0
#define CONFIG_ESP_PHY_ENABLE_CERT_TEST 1
#define GPIO_NUM_4 4
#define GPIO_MODE_INPUT 1
#define GPIO_MODE_OUTPUT 2
#define GPIO_PULLDOWN_ENABLE 1
#define IQ_WORDS 16380u
#define MACSTR "%02x:%02x:%02x:%02x:%02x:%02x"
#define MAC2STR(m) (m)[0],(m)[1],(m)[2],(m)[3],(m)[4],(m)[5]
typedef struct { uint64_t pin_bit_mask; int mode, pull_down_en; } gpio_config_t;
static int esp_efuse_mac_get_default(uint8_t *m) { memset(m, 1, 6); return 0; }
static int gpio_config(gpio_config_t *g) { assert(g->pin_bit_mask==16); return 0; }
static char logbuf[512];
static void reply(const char *s) { strcat(logbuf,s); }
static bool gain_applied=true;
static unsigned sent;
static void burst_phase_disarm(void) {}
static void burst_send_capture(unsigned n,unsigned format,unsigned elapsed) {
    assert(!format && elapsed==100);
    sent=n;
}
static bool acquire_iq(unsigned n,unsigned rate,unsigned *elapsed);
#ifdef SAWAIZ_FIXTURE_TX
static bool rx_ready;
static unsigned frequency_mhz, clock_us, trigger_us, pulses;
static void prepare_rx_settle(unsigned t) { clock_us+=t; rx_ready=true; }
static void prepare_rx(void) { prepare_rx_settle(3000); }
static int gpio_set_level(int pin,int level) { assert(pin==4); if(level) trigger_us=clock_us; return 0; }
static void esp_rom_delay_us(unsigned us) { clock_us+=us; }
static void esp_phy_test_start_stop(int mode) { assert(mode==0||mode==3); }
static void esp_phy_wifi_tx_tone(int on,unsigned chan,unsigned backoff) {
    assert(chan==1 && (on ? backoff==120 : !backoff));
    pulses+=on;
}
#else
#define GAIN_MANUAL 1
static int gain_mode=GAIN_MANUAL;
static int64_t sawaiz_capture_start_us, now;
static bool signal_high, timeout;
static void prepare_rx(void) {}
static int64_t esp_timer_get_time(void) { return now+=timeout?1000000:1; }
static int gpio_get_level(int pin) { assert(pin==4); return signal_high || (!timeout && now>2); }
#endif
#include "sawaiz_fixture.h"
static bool acquire_iq(unsigned n,unsigned rate,unsigned *elapsed) {
    assert(n==1600 && rate==6);
#ifdef SAWAIZ_FIXTURE_TX
    assert(rx_ready && pulses==1);
    clock_us+=100;
#else
    if (!wait_fixture()) return false;
    sawaiz_capture_start_us=esp_timer_get_time();
#endif
    *elapsed=100;
    return true;
}
int main(void) {
    assert(sawaiz_identity("BENCH?"));
#ifdef SAWAIZ_FIXTURE_TX
    assert(strstr(logbuf,"BENCH 1 C3 FIXTURE_TX"));
    assert(sawaiz_tx_bench_command("TXRX 2412 120 100 120 120 FIXTURE 100"));
    assert(pulses==2 && sent==1600 && clock_us-trigger_us==540);
    assert(strstr(logbuf,"TXRX OK"));
#else
    assert(strstr(logbuf,"BENCH 1 C3 RX"));
    signal_high=true;
    assert(sawaiz_arm("ARMCAP 1600 6") && !sent && strstr(logbuf,"ERR arm_setup"));
    signal_high=false; timeout=true;
    assert(sawaiz_arm("ARMCAP 1600 6") && !sent && strstr(logbuf,"ERR trigger_timeout"));
    timeout=false; now=0;
    assert(sawaiz_arm("ARMCAP 1600 6") && sent==1600 && strstr(logbuf,"ARMED\nTRIGGER 1 "));
#endif
    return 0;
}
