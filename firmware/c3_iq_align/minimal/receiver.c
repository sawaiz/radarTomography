// SPDX-License-Identifier: GPL-3.0-or-later
// ESP-SDR C3 derivative for bounded USB receive experiments.
#include <inttypes.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include "driver/usb_serial_jtag.h"
#include "esp_event.h"
#include "esp_log.h"
#include "esp_rom_crc.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "heap_memory_layout.h"
#include "nvs_flash.h"
#include "soc/soc.h"

#include "burst_phase.h"
#include "burst_serial.h"
#include "burst_gpio.h"
#include "burst_version.h"
#include "spectrum.h"
#include "rx_recalibration.h"
#include "rx_tuning.h"
#include "rx_lo.h"
#include "esp_rom_sys.h"

#include "esp_phy_cert_test.h"
#include "esp_mac.h"
#include "esp_heap_caps.h"
#include "math.h"
#if CONFIG_ESP_SDR_UART_ENABLED || defined(SAWAIZ_FIXTURE_TX) || !CONFIG_ESP_PHY_ENABLE_CERT_TEST
#error "Minimal USB C3 receiver only"
#endif
// All application allocations below 0x3fca0000. Never write the upper ROM half of bank B.
SOC_RESERVE_MEMORY_REGION(0x3fca0000, 0x3fcdf060, dual_rx);
#define IQ_WORDS 16380u
#define IQ_BUFFER ((uint32_t *)0x3fca0000u)
#define BANK_B ((uint32_t *)0x3fcc0000u)
#define SAVED ((uint32_t *)0x3fcb0000u)
#define SRAM_OWNER_REG 0x600c1020u
extern void stop_tx_tone(unsigned);
extern void rom_pbus_workmode(void);
extern void rom_pbus_xpd_rx_on(unsigned);
extern void rom_pbus_xpd_tx_off(void);
extern void rom_pbus_xpd_tx_on(unsigned);
extern void force_txon_mode(unsigned, unsigned, unsigned);
extern void force_tx_gain(unsigned, unsigned, int);
extern void rom_set_rxclk_en(unsigned);
extern void set_chanfreq(unsigned, unsigned);
extern void phy_set_freq(unsigned, int);
extern unsigned rom1_chip_i2c_readReg(unsigned, unsigned, unsigned);
extern void rom1_chip_i2c_writeReg(unsigned, unsigned, unsigned, unsigned);
static unsigned frequency_mhz = 2412;
static bool rx_ready;
#if defined(SAWAIZ_C3_IQALIGN)
volatile int64_t sawaiz_capture_start_us;
#endif
static void tune_rx(unsigned mhz) {
    static unsigned calibrated_mhz;
    if (calibrated_mhz != mhz || rx_recalibration_stale()) {
        rx_recalibrate(mhz);
        calibrated_mhz = mhz;
    }
    rx_lo_plan_t plan = rx_lo_plan(mhz);
    bool channel = (mhz >= 2412 && mhz <= 2472 && (mhz - 2412) % 5 == 0) || mhz == 2484;
    rx_lo_select(false);
    set_chanfreq(channel ? mhz : 2412, 0);
    if (!channel) phy_set_freq(plan.mhz, plan.offset_khz);
}
#define send_bytes burst_serial_send
static void reply(const char *s) {
    (void)send_bytes(s, strlen(s));
}
#include "burst_gain.h"
#include "burst_limits.h"

static void prepare_rx_settle(unsigned settle_us) {
    if (rx_ready && !rx_recalibration_stale()) {
        if (gain_mode == GAIN_MANUAL) gain_applied = rx_gain_verified_check(gain_code);
        return;
    }
    tune_rx(frequency_mhz);
    stop_tx_tone(1);
    rom_pbus_workmode();
    rom_pbus_xpd_tx_off();
    rom_pbus_xpd_rx_on(1);
    rom_set_rxclk_en(1);
    rx_lo_select(rx_lo_plan(frequency_mhz).alternate);
    esp_rom_delay_us(settle_us);
    gain_apply();
    rx_ready = true;
}

static void prepare_rx(void) {
    prepare_rx_settle(3000);
}

#ifdef SAWAIZ_ROTATE
#include "sawaiz_deadline.h"
#endif
static portMUX_TYPE capture_mux = portMUX_INITIALIZER_UNLOCKED;
#include "soc/usb_serial_jtag_reg.h"
// Bounded wait for a future USB frame, never enable RF while waiting.
static int sof_target=-1;
static unsigned sof_frame(void) {
    return REG_READ(USB_SERIAL_JTAG_FRAM_NUM_REG)&2047u;
}
static bool __attribute__((unused)) sof_wait(void) {
    if (sof_target<0) return true;
    unsigned target=sof_target;
    sof_target=-1;
    int64_t end=esp_timer_get_time()+900000;
    while (esp_timer_get_time()<end) {
        unsigned left=(target-sof_frame())&2047u;
        if (left==0) return true;
        if (left>850) return false;
        if (left>4) vTaskDelay(1);
    }
    return false;
}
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

#define CTRL 0x60033d5cu
#define INDEX 0x60033d60u
#define MARK 0xa5a0055au

static void probe(unsigned bank) {
    uint32_t *dst=bank?BANK_B:IQ_BUFFER,*other=bank?IQ_BUFFER:BANK_B;
    for(unsigned i=0;i<16384;i++) dst[i]=other[i]=MARK;
    unsigned readable=0;
    taskENTER_CRITICAL(&capture_mux);
    uint32_t old=REG_READ(SRAM_OWNER_REG);
    uint32_t ctrl=0x80014000u-4;
    REG_WRITE(CTRL,0);
    REG_WRITE(0x60033d90, (1u<<6)|(2u<<12)|(3u<<18));
    REG_WRITE(SRAM_OWNER_REG,(old&~15u)|(bank?4u:2u));
    __asm__ volatile("fence rw,rw" ::: "memory");
    int64_t start=esp_timer_get_time();
    REG_WRITE(CTRL,ctrl);
    REG_WRITE(CTRL,ctrl|(1u<<19));
    REG_WRITE(CTRL,ctrl);
    while(esp_timer_get_time()-start<100) {}
    for(unsigned j=0;j<16;j++) readable+=((volatile uint32_t*)other)[j]==MARK;
    while(!(REG_READ(CTRL)&(1u<<18)) && esp_timer_get_time()-start<2000) {}
    unsigned us=esp_timer_get_time()-start;
    unsigned idx=REG_READ(INDEX)&16383;
    REG_WRITE(CTRL,0);
    REG_WRITE(SRAM_OWNER_REG,old);
    __asm__ volatile("fence rw,rw" ::: "memory");
    taskEXIT_CRITICAL(&capture_mux);
    unsigned changed=0,unexpected=0;
    for(unsigned j=0;j<16384;j++) {changed+=dst[j]!=MARK; unexpected+=other[j]!=MARK;}
    char msg[112];
    snprintf(msg,sizeof(msg),"PROBE %u %u %u %u %u %u\n",bank,changed,unexpected,readable,us,idx);
    reply(msg);
}
#include "burst_capture.h"

typedef struct {
    unsigned us, wraps, index, swaps, readable, edge, holes;
} ring_stats;
static void describe(char *msg, size_t n, ring_stats *r) {
    snprintf(msg,n,"DUAL %u %u %u %u %u %u %u\n",r->us,r->wraps,r->index,
             r->swaps,r->readable,r->edge,r->holes);
}
// One enable spanning four revolutions. B starts, A holds the final prefix.
// Only access the released block during a revolution. No calls into USB here.
static bool ring_rx(ring_stats *r) {
    *r=(ring_stats){0};
    for (unsigned j=0;j<16384;j++) IQ_BUFFER[j]=BANK_B[j]=MARK;
    if (!sof_wait()) return false;
    taskENTER_CRITICAL(&capture_mux);
    uint32_t old=REG_READ(SRAM_OWNER_REG), base=old&~15u, ctrl=0x34000u;
    REG_WRITE(CTRL,0);
    REG_WRITE(0x60033d90,(1u<<6)|(2u<<12)|(3u<<18));
    REG_WRITE(SRAM_OWNER_REG,base|4u);
    REG_WRITE(CTRL,ctrl|(1u<<18));
    REG_WRITE(CTRL,ctrl);
    int64_t start=esp_timer_get_time();
    REG_WRITE(CTRL,ctrl|(1u<<31));
    unsigned prev=0;
    while (esp_timer_get_time()-start<5000) {
        unsigned idx=REG_READ(INDEX)&16383;
        if (idx<prev) r->wraps++;
        prev=idx;
        if (r->wraps>=3 && idx>=15800) break;
        if (r->swaps==r->wraps && idx>=5300 && r->swaps<4) {
            unsigned to_a=!(r->swaps&1);
            volatile uint32_t *released=to_a?BANK_B:IQ_BUFFER;
            REG_WRITE(SRAM_OWNER_REG,base|(to_a?2u:4u));
            (void)REG_READ(SRAM_OWNER_REG);
            __asm__ volatile("fence rw,rw" ::: "memory");
            r->swaps++;
            for(unsigned j=0;j<64;j++) {
                uint32_t w=released[idx-128+j];
                r->readable+=w!=MARK && w!=0 && w!=0xffffffff;
            }
            if (r->swaps<4)
                for(unsigned j=0;j<10000;j++) released[j]=MARK;
        }
    }
    REG_WRITE(CTRL,0);
    REG_WRITE(SRAM_OWNER_REG,old);
    __asm__ volatile("fence rw,rw" ::: "memory");
    r->us=esp_timer_get_time()-start;
    r->index=prev;
    taskEXIT_CRITICAL(&capture_mux);
    while (r->edge<15800 && BANK_B[r->edge]==MARK) r->edge++;
    for(unsigned j=0;j<IQ_WORDS;j++) {
        if(j>=15800) IQ_BUFFER[j]=0;
        else if(j>=r->edge) IQ_BUFFER[j]=BANK_B[j];
        r->holes+=IQ_BUFFER[j]==MARK;
    }
    return r->wraps==3 && r->swaps==4 && r->index>=15800 &&
           r->edge>=5200 && r->edge<5500 && !r->holes && r->us>=4030 && r->us<=4100;
}
// +6 MHz pilot at 16 MS/s. Integrate in 4 us blocks across a 72 us window.
static void pilot_capture(char *saved,unsigned *offset,ring_stats *r) {
    unsigned elapsed=r->us;

    int64_t start=esp_timer_get_time();
    static const int c[8]={256,-181,0,181,-256,181,0,-181};
    static const int s[8]={0,181,-256,181,0,-181,256,-181};
    static int32_t re[255], im[255];
    int64_t best=-1, sum=0;
    unsigned first=0;
    for (unsigned j=0;j<255;j++) {
        int32_t a=0,b=0;
        for (unsigned k=0;k<64;k++) {
            uint32_t w=IQ_BUFFER[j*64+k];
            int i=(int)((w&1023u)^512u)-512;
            int q=512-(int)(((w>>10)&1023u)^512u);
            a+=i*c[k%8]+q*s[k%8];
            b+=q*c[k%8]-i*s[k%8];
        }
        re[j]=a; im[j]=b;
        sum+=(int64_t)a*a+(int64_t)b*b;
        if (j>=18) sum-=(int64_t)re[j-18]*re[j-18]+(int64_t)im[j-18]*im[j-18];
        if (j>=17 && sum>best) { best=sum; first=j-17; }
    }
    // Phases of two blocks spaced by 40 us, in millidegrees.
    int phase[2];
    for (int k=0;k<2;k++) {
        unsigned j=first+4+10*k;
        phase[k]=(int)lroundf(57295.7795f*atan2f((float)im[j],(float)re[j]));
    }
    char msg[112];
    snprintf(msg,sizeof(msg),"PILOT %u %d %d %u %u %u\n",first,phase[0],phase[1],
             (unsigned)(best/(18LL*16384*16384)),elapsed,(unsigned)(esp_timer_get_time()-start));
    unsigned k=first*64u;
    *offset=k>384 ? k-384 : 0;
    if (*offset>IQ_WORDS-2048u) *offset=IQ_WORDS-2048u;
    strcpy(saved,msg);
}
#define SERIES_MAX 8u
#define SERIES_MS 1050u
static bool series_target(unsigned target,unsigned i) {
    if (i) vTaskDelay(pdMS_TO_TICKS(400));
    unsigned frame=(target+i*SERIES_MS)&2047u;
    unsigned left=(frame-sof_frame())&2047u;
    if (left<50 || left>800) return false;
    sof_target=(frame+2048u-3u)&2047u;
    return true;
}

#include <stdlib.h>
#define SERIES_WORDS 2048u
static void series_rx(unsigned target,unsigned count) {
    static char reports[SERIES_MAX][112];
    static unsigned offsets[SERIES_MAX];
    static ring_stats stats[SERIES_MAX];
    uint32_t *saved=SAVED;
    reply("ARMED\n");
    for (unsigned i=0;i<count;i++) {
        prepare_rx();
        if (!series_target(target,i) || !ring_rx(&stats[i])) goto fail;
        pilot_capture(reports[i],&offsets[i],&stats[i]);
        memcpy(saved+i*SERIES_WORDS,IQ_BUFFER+offsets[i],SERIES_WORDS*sizeof(uint32_t));
    }
    for (unsigned i=0;i<count;i++) {
        char msg[96];
        snprintf(msg,sizeof(msg),"SHOT %u %u %u\n",i,(target+i*SERIES_MS)&2047u,offsets[i]);
        reply(msg);
        describe(msg,sizeof(msg),&stats[i]);
        reply(msg);
        reply(reports[i]);
        memcpy(IQ_BUFFER,saved+i*SERIES_WORDS,SERIES_WORDS*sizeof(uint32_t));
        if (!burst_send_capture(SERIES_WORDS,0,0)) goto fail;
    }
    reply("END\n");
    return;
fail:
    sof_target=-1;
    reply("ERR series\n");
}

// RX-only endurance check. Allow RTOS ticks while A is active, with B
// returned to the CPU. No change to watchdog settings or TX scheduling.
static void endurance(void) {
    prepare_rx();
    unsigned swaps=0,wraps=0,prev=0,largest=0,live=0,late=0;
    uint32_t ctrl=0x34000u;
    taskENTER_CRITICAL(&capture_mux);
    uint32_t old=REG_READ(SRAM_OWNER_REG),base=old&~15u;
    REG_WRITE(CTRL,0);
    REG_WRITE(0x60033d90,(1u<<6)|(2u<<12)|(3u<<18));
    REG_WRITE(SRAM_OWNER_REG,base|4u);
    REG_WRITE(CTRL,ctrl|(1u<<18));
    REG_WRITE(CTRL,ctrl);
    int64_t start=esp_timer_get_time();
    REG_WRITE(CTRL,ctrl|(1u<<31));
    while (esp_timer_get_time()-start<1200000) {
        unsigned idx=REG_READ(INDEX)&16383;
        unsigned delta=(idx-prev)&16383;
        if (delta>largest) largest=delta;
        if (idx<prev) wraps++;
        prev=idx;
        if (wraps>swaps) break;
        if (wraps!=swaps || idx<5300) continue;
        unsigned to_a=!(swaps&1);
        volatile uint32_t *released=to_a?BANK_B:IQ_BUFFER;
        if (!to_a) taskENTER_CRITICAL(&capture_mux);
        REG_WRITE(SRAM_OWNER_REG,base|(to_a?2u:4u));
        (void)REG_READ(SRAM_OWNER_REG);
        __asm__ volatile("fence rw,rw" ::: "memory");
        if (to_a) taskEXIT_CRITICAL(&capture_mux);
        if (idx>=5500) late++;
        swaps++;
        for (unsigned j=0;j<64;j++) {
            uint32_t w=released[idx-128+j];
            live+=w!=0 && w!=0xffffffff && w!=MARK;
        }
    }
    if (swaps&1) taskENTER_CRITICAL(&capture_mux);
    REG_WRITE(CTRL,0);
    REG_WRITE(SRAM_OWNER_REG,old);
    __asm__ volatile("fence rw,rw" ::: "memory");
    unsigned us=esp_timer_get_time()-start;
    taskEXIT_CRITICAL(&capture_mux);
    char msg[100];
    snprintf(msg,sizeof(msg),"STREAM %u %u %u %u %u %u %u\n",
             us,wraps,prev,swaps,largest,late,live);
    reply(msg);
}

static void handle_command(char *line) {
    if (sawaiz_identity(line)) return;
    if (!strcmp(line,"STREAM?")) {endurance();return;}
    unsigned target,count;
    char tail,msg[96];
    if (!strcmp(line,"FRAME?")) {
        snprintf(msg,sizeof(msg),"FRAME %u\n",sof_frame());
        reply(msg);return;
    }
    if (!strcmp(line,"RING?")) {
        ring_stats stats;
        prepare_rx();
        ring_rx(&stats);
        describe(msg,sizeof(msg),&stats);
        reply(msg);return;
    }
    if (sscanf(line,"DUALRX %u %u %c",&target,&count,&tail)==2 &&
        target<2048 && count && count<=SERIES_MAX && gain_mode==GAIN_MANUAL && gain_code==44) {
        series_rx(target,count);return;
    }
    if (!strcmp(line,"FREQ 2437")) {reply("OK\n");return;}
    if (gain_command(line)) return;
    if (!strcmp(line,"MEM?")) {
        char msg[88];
        snprintf(msg,sizeof(msg),"MEM %u %u %p %u\n",(unsigned)esp_get_free_heap_size(),
            (unsigned)esp_get_minimum_free_heap_size(),(void*)&line,sof_frame());
        reply(msg);return;
    }
    if (!strcmp(line,"TESTA")) {probe(0);return;}
    if (!strcmp(line,"TESTB")) {probe(1);return;}
    reply("ERR command\n");
}
void app_main(void) {
    esp_log_level_set("*",ESP_LOG_NONE);
    esp_wifi_power_domain_on();
    esp_phy_rftest_config(1);
    esp_phy_rftest_init();
    frequency_mhz=2437;
    gain_mode=GAIN_MANUAL; gain_code=44;
    prepare_rx();
    burst_serial_init();
    burst_serial_serve(handle_command);
}
