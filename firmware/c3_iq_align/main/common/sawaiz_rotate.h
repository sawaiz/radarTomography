/* SPDX-License-Identifier: GPL-3.0-or-later
 * Stock C3, one antenna. Broadcast marker gates one raw L-LTF snapshot.
 * Never transmit through the receiver's direct PHY configuration. */
#pragma once
#include "esp_now.h"
#include "esp_system.h"
#include "freertos/queue.h"

static const uint8_t broadcast[6]={255,255,255,255,255,255};
typedef struct {
    rotate_clock_t received;
    uint32_t token;
    uint8_t mac[6];
} marker_t;
static QueueHandle_t markers, completions;
static bool needs_reset;

static void marker_received(const esp_now_recv_info_t *info, const uint8_t *data, int len) {
    rotate_clock_t received=rotate_stamp();
    if (len!=8 || memcmp(data,"RL01",4) || memcmp(info->des_addr,broadcast,6)) return;
    marker_t mark={.received=received};
    memcpy(mark.mac,info->src_addr,6);
    memcpy(&mark.token,data+4,4);
    xQueueSend(markers,&mark,0);
}

static void packet_sent(const esp_now_send_info_t *info, esp_now_send_status_t status) {
    rotate_clock_t sent=rotate_stamp();
    if (status!=ESP_NOW_SEND_SUCCESS) sent.us=-1;
    xQueueSend(completions,&sent,0);
}

static void rotate_init(void) {
    markers=xQueueCreate(4,sizeof(marker_t));
    completions=xQueueCreate(2,sizeof(rotate_clock_t));
    ESP_ERROR_CHECK(markers && completions ? ESP_OK : ESP_ERR_NO_MEM);
    ESP_ERROR_CHECK(esp_wifi_set_max_tx_power(8));
    ESP_ERROR_CHECK(esp_now_init());
    esp_now_peer_info_t peer={.ifidx=WIFI_IF_STA,.channel=1};
    memcpy(peer.peer_addr,broadcast,6);
    ESP_ERROR_CHECK(esp_now_add_peer(&peer));
    esp_now_rate_config_t rate={.phymode=WIFI_PHY_MODE_11G,.rate=WIFI_PHY_RATE_6M};
    ESP_ERROR_CHECK(esp_now_set_peer_rate_config(broadcast,&rate));
    ESP_ERROR_CHECK(esp_now_register_recv_cb(marker_received));
    ESP_ERROR_CHECK(esp_now_register_send_cb(packet_sent));
}

static bool queue_packet(const char *kind, uint32_t token) {
    uint8_t buf[8];
    memcpy(buf,kind,4);
    memcpy(buf+4,&token,4);
    return esp_now_send(broadcast,buf,sizeof(buf))==ESP_OK;
}

static bool wait_packet(rotate_clock_t *done) {
    if (!xQueueReceive(completions,done,pdMS_TO_TICKS(200))) return false;
    return done->us>=0;
}

static bool send_packet(const char *kind, uint32_t token, rotate_clock_t *done) {
    return queue_packet(kind,token) && wait_packet(done);
}

/* One over-air marker per bounded series. No USB timing or re-arm between
 * events. Never switch roles after entering the direct receive path. */
#define PAIR_PERIOD_US 350000
#define PAIR_LEAD_US 160
#define PAIR_MAX 16

static void fixed_tx(unsigned token, unsigned count, unsigned gap) {
    char buf[96];
    rotate_clock_t base, first, last;
    if (!send_packet("RL01",token,&base)) { reply("ERR marker\n"); return; }
    for (unsigned i=0;i<count;i++) {
        rotate_clock_t due=base;
        due.us+=(int64_t)i*PAIR_PERIOD_US;
        rotate_coarse(&due,ROTATE_INTERVAL_US);
        if (!rotate_tx_due(due) || !queue_packet("RL02",token+i)) {
            reply("ERR first\n"); return;
        }
        if (gap) esp_rom_delay_us(gap);
        if (!queue_packet("RL03",token+i) || !wait_packet(&first) || !wait_packet(&last)) { reply("ERR second\n"); return; }
        snprintf(buf,sizeof(buf),"PAIR %08x %u %" PRId64 " %" PRId64 "\n",
                 token,i,first.us,last.us);
        reply(buf);
    }
}

static void fixed_rx(marker_t mark, unsigned count, unsigned gain) {
    char buf[96];
    gain_code=gain;
    gain_mode=GAIN_MANUAL;
    burst_phase_disarm();
    prepare_rx();
    for (unsigned i=0;i<count;i++) {
        if (!gain_applied || gain_code!=gain || rx_recalibration_stale()) {
            reply("ERR rx_state\n"); return;
        }
        snapshot_at.us=mark.received.us+ROTATE_INTERVAL_US-PAIR_LEAD_US+(int64_t)i*PAIR_PERIOD_US;
        snapshot_late_us=ROTATE_LATE_US;
        unsigned elapsed;
        if (!acquire_iq(IQ_WORDS,6,&elapsed)) {
            if (!gain_applied) reply("ERR gain\n");
            return;
        }
        snprintf(buf,sizeof(buf),"IQPAIR %08" PRIx32 " %u %" PRId64 " %" PRId64 "\n",
                 mark.token,i,snapshot_at.us,sawaiz_capture_start_us);
        reply(buf);
        burst_send_capture(IQ_WORDS,0,elapsed);
    }
}

static void rotate_command(const char *line) {
    char buf[128],extra;
    unsigned token,gain;
    uint8_t mac[6];
    if (!strcmp(line,"ROTATE?")) {
        if (esp_wifi_get_mac(WIFI_IF_STA,mac)!=ESP_OK) { reply("ERR mac\n"); return; }
        snprintf(buf,sizeof(buf),"ROTATE 2 " MACSTR " %s\n",MAC2STR(mac),
                 needs_reset ? "RESET" : "READY");
        reply(buf);
        return;
    }
    if (!strcmp(line,"ROTATE RESET")) {
        reply("RESTART\n");
        vTaskDelay(pdMS_TO_TICKS(80));
        esp_restart();
    }
    if (needs_reset) { reply("ERR reset_required\n"); return; }
    unsigned count=0,gap=0;
    if (!strcmp(line,"ROTATE PAIR?")) { reply("PAIR 1 16 350000 160\n"); return; }
    if (sscanf(line,"ROTATE SEND %8x %u %u %c",&token,&count,&gap,&extra)==3 &&
        token && count && count<=PAIR_MAX && gap<=200) {
        needs_reset=true;
        fixed_tx(token,count,gap);
        return;
    }
    if (sscanf(line,"ROTATE TX %8x %c",&token,&extra)==1 && token) {
        needs_reset=true;
        rotate_clock_t t;
        if (!send_packet("RL01",token,&t)) { reply("ERR marker\n"); return; }
        rotate_coarse(&t,ROTATE_INTERVAL_US);
        if (!rotate_tx_due(t) || !send_packet("RL02",token,&t)) {
            reply("ERR pilot\n"); return;
        }
        snprintf(buf,sizeof(buf),"SENT %08x\n",token);
        reply(buf);
        return;
    }
    unsigned rate=16;
    bool late=!strncmp(line,"ROTATE LATE ",12);
    bool extended=late || !strncmp(line,"ROTATE IQ ",10);
    bool fixed=!strncmp(line,"ROTATE HOLD ",12);
    int fields=fixed ?
        sscanf(line+12,"%8x %hhx:%hhx:%hhx:%hhx:%hhx:%hhx %u %u %c",
               &token,&mac[0],&mac[1],&mac[2],&mac[3],&mac[4],&mac[5],&gain,&count,&extra) :
        extended ?
        sscanf(line+(late ? 12 : 10),"%8x %hhx:%hhx:%hhx:%hhx:%hhx:%hhx %u %u %c",
               &token,&mac[0],&mac[1],&mac[2],&mac[3],&mac[4],&mac[5],&gain,&rate,&extra) :
        sscanf(line,"ROTATE RX %8x %hhx:%hhx:%hhx:%hhx:%hhx:%hhx %u %c",
               &token,&mac[0],&mac[1],&mac[2],&mac[3],&mac[4],&mac[5],&gain,&extra);
    rotate_rate_t plan;
    if (fields!=((extended || fixed) ? 9 : 8) || (fixed && (!count || count>PAIR_MAX)) || !token || gain>79 || !rotate_rate(rate,late,&plan)) {
        reply("ERR rotate_args\n"); return;
    }
    needs_reset=true;
    xQueueReset(markers);
    if (fixed) reply("ARMED PAIR\n");
    else if (extended) {
        snprintf(buf,sizeof(buf),"ARMED %u %u\n",rate,plan.lead_us);
        reply(buf);
    } else reply("ARMED\n");
    marker_t mark;
    int64_t end=esp_timer_get_time()+4000000;
    do {
        if (esp_timer_get_time()>=end || !xQueueReceive(markers,&mark,pdMS_TO_TICKS(50))) {
            if (esp_timer_get_time()<end) continue;
            reply("ERR marker_timeout\n"); return;
        }
        if (token==mark.token && !memcmp(mac,mark.mac,6)) break;
    } while (true);
    if (fixed) { fixed_rx(mark,count,gain); return; }
    unsigned delay_us=ROTATE_INTERVAL_US-plan.lead_us;
    snapshot_at.us=mark.received.us+delay_us;
    snapshot_at.cycle=mark.received.cycle+delay_us*ROTATE_MHZ;
    snapshot_late_us=plan.lead_us<ROTATE_LATE_US ? plan.lead_us : ROTATE_LATE_US;
    gain_code=gain;
    gain_mode=GAIN_MANUAL;
    prepare_rx();
    if (!gain_applied || gain_code!=gain) { reply("ERR gain\n"); return; }
    unsigned elapsed;
    burst_phase_disarm();
    if (!acquire_iq(IQ_WORDS,plan.divider,&elapsed)) {
        if (!gain_applied) reply("ERR gain\n");
        return;
    }
    snprintf(buf,sizeof(buf),"PILOT %08x %" PRId64 " %" PRId64 "\n",
             token,mark.received.us,sawaiz_capture_start_us);
    reply(buf);
    burst_send_capture(IQ_WORDS,0,elapsed);
}
