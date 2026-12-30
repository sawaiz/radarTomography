/* Host-only register model, including stale, missing and delayed completion. */
#include <assert.h>
#include <stdio.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <zlib.h>

#define SRAM_OWNER_REG 0x600c1020u
#define IQTX_FENCE() ((void)0)
#define IRAM_ATTR
#define taskENTER_CRITICAL(m) assert(!locked++)
#define taskEXIT_CRITICAL(m) assert(locked--==1)
#define REG_READ(r) reg_read(r)
#define REG_WRITE(r,v) reg_write(r,v)
#define esp_rom_crc32_le crc32
static uint32_t IQ_BUFFER[8192], dac, owner=0x40, route=0x42, last_control;
static bool rx_ready, power, started, timeout, corrupt, stale;
static unsigned channel,frequency_mhz,plays,locked;
static int64_t tick;
static int64_t esp_timer_get_time(void){return ++tick;}
static void reply(const char *s){fputs(s,stdout);}
static void prepare_rx(void){rx_ready=true;}
static void rom_pbus_workmode(void){}
static void rom_pbus_xpd_rx_on(unsigned en){assert(en<=1);}
static void rom_pbus_xpd_tx_on(unsigned en){
    assert(en==1 && rx_ready && !power && channel==6 && frequency_mhz==2437);
    power=true;
    if(corrupt) IQ_BUFFER[0]^=1;
}
static void rom_pbus_xpd_tx_off(void){power=false;}
static void force_tx_gain(unsigned gain,unsigned bb,int dig){
    assert(power && gain==0 && bb==0 && dig==0);
}
static void force_txon_mode(unsigned en,unsigned mode,unsigned ofs){
    assert(power && mode==0 && ofs==0 && en<=1);
}
#define FIXTURE_PIN 4
#define GPIO_MODE_OUTPUT 1
typedef struct { uint64_t pin_bit_mask; unsigned mode; } gpio_config_t;
static unsigned edges, high;
static int gpio_set_level(int pin,unsigned value) {
    assert(pin==4); high=value; edges+=value; return 0;
}
static int gpio_config(gpio_config_t *c){assert(c->pin_bit_mask==16);return 0;}
static void esp_rom_delay_us(unsigned us){assert(high && us==40); tick+=us;}
static uint32_t reg_read(uint32_t addr);
static void reg_write(uint32_t addr,uint32_t value);
#include "sawaiz_iqtx.h"

static uint32_t reg_read(uint32_t addr){
    if(addr==IQTX_ADC)return 0;
    if(addr==SRAM_OWNER_REG)return owner;
    if(addr==IQTX_ROUTE)return route;
    assert(addr==IQTX_DAC);
    return dac|((stale||(started&&!timeout))?IQTX_DONE:0);
}
static void reg_write(uint32_t addr,uint32_t value){
    assert(locked && power);
    if(addr==SRAM_OWNER_REG){owner=value;return;}
    if(addr==IQTX_ROUTE){route=value;return;}
    if(addr==IQTX_ADC){assert(value==0);return;}
    assert(addr==IQTX_DAC);
    dac=value;
    if(!value)started=false;
    if((value&IQTX_EDGE) && (value&IQTX_RUN)){
        assert(!started && owner==0x4a);
        last_control=value;
        plays++;
        started=true;
    }
}
int main(void){
    char line[128];
    while(fgets(line,sizeof(line),stdin)){
        line[strcspn(line,"\r\n")]=0;
        if(!strcmp(line,"!edges"))printf("%u\n",edges);
        else if(!strcmp(line,"!timeout"))timeout=true;
        else if(!strcmp(line,"!stale"))stale=true;
        else if(!strcmp(line,"!corrupt"))corrupt=true;
        else if(!strcmp(line,"!expire"))tick+=31000000;
        else if(!strcmp(line,"!status"))printf("%u %u %u\n",plays,last_control&16383,!!(last_control&(1u<<15)));
        else iqtx_command(line);
        assert(!high && !power && !locked && !started && !dac && route==0x42 && owner==0x40);
        fflush(stdout);
    }
    return 0;
}
