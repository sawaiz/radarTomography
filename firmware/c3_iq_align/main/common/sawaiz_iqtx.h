/* SPDX-License-Identifier: GPL-3.0-or-later
 * Experimental, serial-task-only C3 source. No concurrent ADC or loop mode.
 */
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#ifndef IQTX_FENCE
#define IQTX_FENCE() __asm__ volatile("fence rw,rw" ::: "memory")
#endif
#define IQTX_DAC 0x60033d64u
#define IQTX_ADC 0x60033d5cu
#define IQTX_ROUTE 0x60033d90u
#define IQTX_DONE (1u<<18)
#define IQTX_EDGE (1u<<19)
#define IQTX_RUN (1u<<31)
#define IQTX_MAX 8192u
#define IQTX_CHUNK 16u

static struct {
    unsigned n, used, rate;
    uint32_t crc;
    int64_t expires;
    bool verified;
} iqtx;
static int64_t iqtx_next;

static uint32_t iqtx_crc(void) {
    return esp_rom_crc32_le(0, (const uint8_t *)IQ_BUFFER, 4*iqtx.n);
}

static inline bool iqtx_busy(void) {
    return (REG_READ(SRAM_OWNER_REG)&8u) ||
           ((REG_READ(IQTX_ADC)|REG_READ(IQTX_DAC))&IQTX_RUN);
}

/* Never call vendor dactrig: its first act fills 4096 ramp words at
 * 0x3fcb0000 and would erase the upload.
 *
 * The trigger matches the S3 DAC burst that shares this register
 * (0x60033d64, eight bytes above the ADC control). Measured there, the DAC
 * runs at 40 MS/s unless bit 15 is set, which selects 80 MS/s. Bit 19 is a
 * pulse, as on the ADC. The bank is handed over with the same owner value
 * the C3 receiver uses for a capture. */
static uint32_t iqtx_last_dac;

static void iqtx_tx_on(void) {
    rom_pbus_workmode();
    rom_pbus_xpd_rx_on(0);
    rom_pbus_xpd_tx_on(1);
    /* Weakest vendor ladder step. The samples are also limited to ±127. */
    force_tx_gain(0, 0, 0);
    force_txon_mode(1, 0, 0);
}

static void iqtx_tx_off(void) {
    force_txon_mode(0, 0, 0);
    rom_pbus_xpd_tx_off();
    rom_pbus_workmode();
    rom_pbus_xpd_rx_on(1);
}

static bool IRAM_ATTR iqtx_dac(unsigned n, unsigned rate, unsigned *elapsed) {
    bool done=false;
    *elapsed=0;
    taskENTER_CRITICAL(&capture_mux);
    uint32_t owner=REG_READ(SRAM_OWNER_REG);
    uint32_t dac=REG_READ(IQTX_DAC);
    iqtx_last_dac=dac;
    if ((owner&8u) || (dac&(IQTX_RUN|IQTX_DONE)) || (REG_READ(IQTX_ADC)&IQTX_RUN))
        goto exit_dac;
    REG_WRITE(SRAM_OWNER_REG,(owner&~7u)|2u|8u);
    uint32_t ctrl=IQTX_RUN|(n&0x3fffu);
    if (rate==80) ctrl|=1u<<15;
    IQTX_FENCE();
    int64_t start=esp_timer_get_time();
    REG_WRITE(IQTX_DAC,0);
    REG_WRITE(IQTX_DAC,ctrl);
    REG_WRITE(IQTX_DAC,ctrl|IQTX_EDGE);
    REG_WRITE(IQTX_DAC,ctrl);
    do {
        dac=REG_READ(IQTX_DAC);
        iqtx_last_dac=dac;
        done=(dac&IQTX_DONE)!=0;
        *elapsed=(unsigned)(esp_timer_get_time()-start);
    } while (!done && *elapsed<1500);
    REG_WRITE(IQTX_DAC,0);
    REG_WRITE(IQTX_ADC,0);
    REG_WRITE(SRAM_OWNER_REG,owner);
    IQTX_FENCE();
exit_dac:
    taskEXIT_CRITICAL(&capture_mux);
    return done;
}

static bool iqtx_once(unsigned *elapsed, bool sync) {
    if (sync) {
        gpio_config_t cfg={.pin_bit_mask=1ULL<<FIXTURE_PIN,.mode=GPIO_MODE_OUTPUT};
        if (gpio_set_level(FIXTURE_PIN,0) || gpio_config(&cfg)) return false;
    }
    frequency_mhz=2437;
    channel=6;
    rx_ready=false;
    prepare_rx();
    if (iqtx_busy() || iqtx_crc()!=iqtx.crc) return false;
    iqtx_tx_on();
    bool ok=false;
    if (!iqtx_busy() && iqtx_crc()==iqtx.crc) {
        if (sync && !gpio_set_level(FIXTURE_PIN,1)) {
            esp_rom_delay_us(40);
            if (!gpio_set_level(FIXTURE_PIN,0))
                ok=iqtx_dac(iqtx.n,iqtx.rate,elapsed);
        } else if (!sync) {
            ok=iqtx_dac(iqtx.n,iqtx.rate,elapsed);
        }
    }
    if (sync) gpio_set_level(FIXTURE_PIN,0);
    iqtx_tx_off();
    rx_ready=false;
    return ok;
}

static bool iqtx_hex(const char *s, unsigned digits, uint32_t *value) {
    uint32_t x=0;
    for (unsigned i=0;i<digits;i++) {
        unsigned c=(unsigned char)s[i];
        if (c>='0' && c<='9') c-='0';
        else if (c>='a' && c<='f') c=c-'a'+10;
        else return false;
        x=(x<<4)|c;
    }
    *value=x;
    return true;
}

static void iqtx_reset(const char *message) {
    memset(&iqtx,0,sizeof(iqtx));
    reply(message);
}

/* Fixed-width lowercase hex fits burst_serial's 128-byte lines.
 * CRC over little-endian uint32_t words. Each play consumes its upload. */
static void iqtx_command(const char *s) {
    int64_t now=esp_timer_get_time();
    uint32_t rate,n,crc,offset;
    char answer[96];
    if (!strcmp(s,"IQTX?")) { iqtx_reset("IQTX 1 C3 2437 40,80 8192 16\n"); return; }
    if (!strcmp(s,"IQABORT")) { iqtx_reset("ABORTED\n"); return; }
    if (iqtx_busy()) { iqtx_reset("ERR busy\n"); return; }
    if (!strncmp(s,"IQBEGIN ",8) && strlen(s)==26 && s[12]==' ' && s[17]==' ' &&
        iqtx_hex(s+8,4,&rate) && iqtx_hex(s+13,4,&n) && iqtx_hex(s+18,8,&crc) &&
        (rate==40 || rate==80) && n>=256 && n<=IQTX_MAX && !(n%IQTX_CHUNK)) {
        memset(&iqtx,0,sizeof(iqtx));
        iqtx.n=n; iqtx.rate=rate; iqtx.crc=crc; iqtx.expires=now+30000000LL;
        reply("READY\n"); return;
    }
    if (!iqtx.n || now>=iqtx.expires) { iqtx_reset("ERR inactive\n"); return; }
    if (!strncmp(s,"IQDATA ",7) && strlen(s)==12+5*IQTX_CHUNK && s[11]==' ' &&
        iqtx_hex(s+7,4,&offset) && offset==iqtx.used && offset+IQTX_CHUNK<=iqtx.n) {
        for (unsigned i=0;i<IQTX_CHUNK;i++) {
            uint32_t word;
            if (!iqtx_hex(s+12+5*i,5,&word)) { iqtx_reset("ERR hex\n"); return; }
            for (unsigned k=0;k<2;k++) {
                unsigned v=(word>>(10*k))&1023u;
                if (v>127 && v<897) { iqtx_reset("ERR amplitude\n"); return; }
            }
            IQ_BUFFER[offset+i]=word;
        }
        iqtx.used+=IQTX_CHUNK;
        snprintf(answer,sizeof(answer),"NEXT %u\n",iqtx.used);
        reply(answer); return;
    }
    if (!strcmp(s,"IQCHECK") && iqtx.used==iqtx.n && iqtx_crc()==iqtx.crc) {
        iqtx.verified=true;
        snprintf(answer,sizeof(answer),"VERIFIED %08lx\n",(unsigned long)iqtx.crc);
        reply(answer); return;
    }
    bool sync=!strncmp(s,"IQSYNC FIXTURE ",15);
    if ((sync || !strncmp(s,"IQPLAY FIXTURE ",15)) && strlen(s)==23 && iqtx.verified &&
        iqtx_hex(s+15,8,&crc) && crc==iqtx.crc && iqtx_crc()==crc) {
        if (now<iqtx_next) { iqtx_reset("ERR cooldown\n"); return; }
        iqtx.verified=false;
        unsigned elapsed=0;
        bool ok=iqtx_once(&elapsed,sync);
        iqtx_next=esp_timer_get_time()+1000000LL;
        snprintf(answer,sizeof(answer),"%s %u %u %u %08lx\n",ok?"DAC_DONE":"ERR dac",
                 iqtx.rate,iqtx.n,elapsed,(unsigned long)iqtx_last_dac);
        iqtx_reset(answer); return;
    }
    iqtx_reset("ERR protocol_or_crc\n");
}
