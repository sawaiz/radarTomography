#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <assert.h>
static unsigned frequency_mhz=2412, tx, tunes, restores, writes, reads, fail, time_ticks;
static bool rx_ready=true, stale;
volatile unsigned ringlab_ana_calls;
static struct {bool armed;} burst_phase;
static uint32_t IQ_BUFFER[1024];
static void reply(const char *s){assert(!tx);assert(s);}
static void prepare_rx(void){if(!rx_ready || stale){tunes++;rx_ready=true;stale=false;}}
static void restore_rx_path(void){assert(!tx);restores++;}
static bool rx_recalibration_stale(void){return stale;}
static uint32_t esp_cpu_get_cycle_count(void){return time_ticks++;}
static void esp_rom_delay_us(unsigned n){time_ticks+=n;}
static void esp_phy_wifi_tx_tone(unsigned on,unsigned f,unsigned b){
    assert(on!=tx && f==2412 && b==120);tx=on;
}
static bool acquire_iq(unsigned n,unsigned d,unsigned *us){
    assert(!tx && rx_ready && n==1024 && !d);*us=13;
    IQ_BUFFER[0]=++reads;return reads!=fail;
}
static bool send_bytes(const void *p,size_t n){
    assert(!tx && n==4096 && *(const uint32_t*)p==writes+1);writes++;return true;
}
#include "ringlab_phase.h"
int main(void){
    assert(!ringlab_command("CAP 1024"));
    assert(ringlab_command("PHASE HOLD extra") && !reads);
    frequency_mhz=2413;ringlab_command("PHASE HOLD");assert(!reads);
    frequency_mhz=2412;burst_phase.armed=true;ringlab_command("PHASE HOLD");assert(!reads);
    burst_phase.armed=false;
    ringlab_command("PHASE IDLE");assert(!tunes && !restores && writes==2);
    ringlab_command("PHASE FULL");assert(tunes==1 && !restores && writes==4);
    ringlab_command("PHASE HOLD");assert(tunes==1 && restores==1 && writes==6);
    fail=7;ringlab_command("PHASE HOLD");assert(!tx && restores==1 && writes==6);
    fail=9;ringlab_command("PHASE HOLD");assert(!tx && restores==2 && tunes==2 && writes==6);
    puts("PASS");
}
