/* SPDX-License-Identifier: GPL-3.0-or-later
 * Stock C3, one antenna. Broadcast marker gates one raw L-LTF snapshot.
 * Never transmit through the receiver's direct PHY configuration. */
#pragma once
#include "esp_now.h"
#include "esp_system.h"
#include "freertos/queue.h"

static const uint8_t broadcast[6]={255,255,255,255,255,255};
typedef struct {
    int64_t us;
    uint32_t token;
    uint8_t mac[6];
} marker_t;
static QueueHandle_t markers, completions;
static bool needs_reset;
static int64_t snapshot_at;

static void marker_received(const esp_now_recv_info_t *info, const uint8_t *data, int len) {
    if (len!=8 || memcmp(data,"RL01",4) || memcmp(info->des_addr,broadcast,6)) return;
    marker_t mark={.us=esp_timer_get_time()};
    memcpy(mark.mac,info->src_addr,6);
    memcpy(&mark.token,data+4,4);
    xQueueSend(markers,&mark,0);
}

static void packet_sent(const esp_now_send_info_t *info, esp_now_send_status_t status) {
    int64_t us=status==ESP_NOW_SEND_SUCCESS ? esp_timer_get_time() : -1;
    xQueueSend(completions,&us,0);
}

static void rotate_init(void) {
    markers=xQueueCreate(4,sizeof(marker_t));
    completions=xQueueCreate(2,sizeof(int64_t));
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

static bool until_us(int64_t deadline) {
    while (deadline-esp_timer_get_time()>2500) vTaskDelay(1);
    while (esp_timer_get_time()<deadline) {}
    return esp_timer_get_time()-deadline<150;
}

static int64_t send_packet(const char *kind, uint32_t token) {
    uint8_t buf[8];
    memcpy(buf,kind,4);
    memcpy(buf+4,&token,4);
    int64_t done;
    if (esp_now_send(broadcast,buf,sizeof(buf))!=ESP_OK ||
        !xQueueReceive(completions,&done,pdMS_TO_TICKS(200))) return -1;
    return done;
}

static void rotate_command(const char *line) {
    char buf[128],extra;
    unsigned token,gain;
    uint8_t mac[6];
    if (!strcmp(line,"ROTATE?")) {
        if (esp_wifi_get_mac(WIFI_IF_STA,mac)!=ESP_OK) { reply("ERR mac\n"); return; }
        snprintf(buf,sizeof(buf),"ROTATE 1 " MACSTR " %s\n",MAC2STR(mac),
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
    if (sscanf(line,"ROTATE TX %8x %c",&token,&extra)==1 && token) {
        needs_reset=true;
        int64_t t=send_packet("RL01",token);
        if (t<0 || !until_us(t+20000) || send_packet("RL02",token)<0) {
            reply("ERR pilot\n"); return;
        }
        snprintf(buf,sizeof(buf),"SENT %08x\n",token);
        reply(buf);
        return;
    }
    if (sscanf(line,"ROTATE RX %8x %hhx:%hhx:%hhx:%hhx:%hhx:%hhx %u %c",
               &token,&mac[0],&mac[1],&mac[2],&mac[3],&mac[4],&mac[5],&gain,&extra)!=8 ||
        !token || gain>79) { reply("ERR rotate_args\n"); return; }
    needs_reset=true;
    xQueueReset(markers);
    reply("ARMED\n");
    marker_t mark;
    int64_t end=esp_timer_get_time()+4000000;
    do {
        if (esp_timer_get_time()>=end || !xQueueReceive(markers,&mark,pdMS_TO_TICKS(50))) {
            if (esp_timer_get_time()<end) continue;
            reply("ERR marker_timeout\n"); return;
        }
        if (token==mark.token && !memcmp(mac,mark.mac,6)) break;
    } while (true);
    snapshot_at=mark.us+19600;
    gain_code=gain;
    gain_mode=GAIN_MANUAL;
    prepare_rx();
    if (!gain_applied || gain_code!=gain) { reply("ERR gain\n"); return; }
    unsigned elapsed;
    burst_phase_disarm();
    if (!acquire_iq(IQ_WORDS,6,&elapsed)) {
        if (!gain_applied) reply("ERR gain\n");
        return;
    }
    snprintf(buf,sizeof(buf),"PILOT %08x %" PRId64 " %" PRId64 "\n",
             token,mark.us,sawaiz_capture_start_us);
    reply(buf);
    burst_send_capture(IQ_WORDS,0,elapsed);
}
