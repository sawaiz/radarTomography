/* SPDX-License-Identifier: GPL-3.0-or-later */
#include <assert.h>
#include <stdio.h>
#define CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ 160
#include "sawaiz_deadline.h"

int main(void) {
    rotate_rate_t plan;
    assert(!rotate_rate(0,false,&plan) && !rotate_rate(20,false,&plan));
    assert(rotate_rate(16,false,&plan) && plan.divider==6 && plan.lead_us==400);
    assert(rotate_rate(40,false,&plan) && plan.divider==1 && plan.lead_us==120);
    assert(rotate_rate(80,false,&plan) && plan.divider==0 && plan.lead_us==32);
    assert(rotate_rate(80,true,&plan) && plan.divider==0 && plan.lead_us==16);
    assert(!rotate_rate(40,true,&plan) && !rotate_rate(16,true,&plan));
    /* All intervals cross the 32-bit wrap here. */
    uint32_t base=UINT32_MAX-1000000u;
    const unsigned intervals[]={19600,19880,19968,19984,20000};
    for (unsigned i=0; i<5; ++i) {
        unsigned us=intervals[i];
        uint32_t target=base+us*ROTATE_MHZ;
        assert(target<base);
        for (int offset=-4000; offset<=25000; ++offset) {
            uint32_t now=target+(uint32_t)offset;
            assert(rotate_in_window((int32_t)(now-target)) ==
                   (offset>=-3200 && offset<24000));
        }
    }
    assert(rotate_in_window((int32_t)(UINT32_MAX-10u)));
    assert(rotate_in_window((int32_t)(10u-UINT32_MAX)));
    assert(!rotate_in_window(INT32_MIN));
    assert(!rotate_in_window(INT32_MAX));
    puts("PASS: C3 signed deadline guard, counter wrap and late cutoff");
}
